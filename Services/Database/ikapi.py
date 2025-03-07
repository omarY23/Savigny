import argparse
import logging
import json
import http.client
import urllib.request, urllib.parse, urllib.error
import multiprocessing
import sys
import time
import os
import re
import subprocess

from database import db
from models import APIResult, ChatThread, Combination_Keywords, Summary
from app import app

def print_usage(progname):
    print(f"python {progname} -t token")

class IKApi:
    def __init__(self, args):
        self.logger = logging.getLogger('ikapi')
        self.headers = {'Authorization': f'Token {args.token}', 'Accept': 'application/json'}
        self.basehost = 'api.indiankanoon.org'
        self.queue = multiprocessing.Queue(20)
        self.num_workers = args.numworkers
        self.maxpages = args.maxpages
        self.addedtoday = args.addedtoday
        self.fromdate = args.fromdate
        self.todate = args.todate
        self.sortby = args.sortby

        if self.maxpages > 100:
            self.maxpages = 100

        with app.app_context():
            db.session.execute(db.text("PRAGMA journal_mode=WAL;"))
            db.session.execute(db.text("PRAGMA busy_timeout = 15000;"))
            db.session.commit()
            self.logger.debug("WAL mode and busy timeout set for SQLite")

    def call_api_direct(self, url):
        connection = http.client.HTTPSConnection(self.basehost)
        connection.request('POST', url, headers=self.headers)
        response = connection.getresponse()
        results = response.read()
        if isinstance(results, bytes):
            results = results.decode('utf8')
        return results

    def call_api(self, url):
        count = 0
        while count < 5:
            try:
                results = self.call_api_direct(url)
            except Exception as e:
                self.logger.warning('Error in call_api %s %s', url, e)
                count += 1
                time.sleep(count * 1)
                continue
            if results is None or (isinstance(results, str) and re.match('error code:', results)):
                self.logger.warning('Error in call_api %s %s', url, results)
                count += 1
                time.sleep(count * 1)
            else:
                break
        self.logger.debug(f"API call to {url} returned: {results[:100]}...")
        return results

    def fetch_doc(self, docid):
        url = f'/doc/{docid}/'
        response = self.call_api(url)
        self.logger.debug(f"Fetched doc {docid}: {response[:100]}...")
        return response

    def search(self, q, pagenum, maxpages):
        q = urllib.parse.quote_plus(q.encode('utf8'))
        url = f'/search/?formInput={q}&pagenum={pagenum}&maxpages={maxpages}'
        response = self.call_api(url)
        self.logger.debug(f"Search query '{q}' at page {pagenum}: {response[:100]}...")
        return response

    def save_search_results(self, q, chat_thread_id, maxpages=None, limit=3):
        if maxpages is None:
            maxpages = self.maxpages

        pagenum = 0
        processed_count = 0
        docids = []
        responses = []

        while pagenum < maxpages and processed_count < limit:
            results = self.search(q, pagenum, self.maxpages)
            if not results:
                self.logger.warning('No results for query: %s, pagenum: %d', q, pagenum)
                break

            try:
                obj = json.loads(results)
            except json.JSONDecodeError as e:
                self.logger.error('Failed to parse JSON response: %s', e)
                break

            if 'errmsg' in obj:
                self.logger.warning('Error: %s, pagenum: %d q: %s', obj['errmsg'], pagenum, q)
                break
            if 'docs' not in obj or len(obj['docs']) <= 0:
                break

            docs = obj['docs'][:limit - processed_count]
            self.logger.warning('Num results: %d (limited to %d remaining), pagenum: %d found: %s q: %s',
                                len(docs), limit - processed_count, pagenum, obj.get('found', 'unknown'), q)

            for doc in docs:
                if processed_count >= limit:
                    break
                docid = doc['tid']
                title = doc['title']
                jsonstr = self.fetch_doc(docid)
                try:
                    d = json.loads(jsonstr)
                    if 'errmsg' in d:
                        self.logger.error('Error fetching doc %s: %s', docid, d['errmsg'])
                        continue
                    responses.append((jsonstr, docid))
                    processed_count += 1
                except Exception as e:
                    self.logger.error('Error processing doc %s: %s', docid, e)
            pagenum += 1

        # Deduplicate based on existing APIResult entries for this chat_thread_id
        with app.app_context():
            existing_tids = {r.tid for r in APIResult.query.filter_by(chat_thread_id=chat_thread_id).all()}
            seen_tids = set(existing_tids)
            unique_responses = []
            for response, tid in responses:
                if tid not in seen_tids:
                    seen_tids.add(tid)
                    unique_responses.append((response, tid))
                    docids.append(tid)
                else:
                    self.logger.debug(f"Skipped duplicate tid {tid} for chat_thread_id {chat_thread_id}")

        # Save unique responses
        for response, tid in unique_responses:
            self.logger.info(f'Saving response for tid {tid}')
            if not self.save_json_to_db(response, chat_thread_id, tid):
                self.logger.error(f"Failed to save response for tid {tid} for query {q}")

        self.logger.info(f"Processed {len(docids)} unique docs for query '{q}'")
        return docids

    def save_json_to_db(self, results, chat_thread_id, tid=None):
        try:
            with app.app_context():
                if tid is None:
                    try:
                        json_data = json.loads(results)
                        tid = json_data.get("tid")
                    except json.JSONDecodeError:
                        self.logger.warning("Failed to parse tid from results JSON")
                        tid = None

                api_result = APIResult(
                    chat_thread_id=chat_thread_id,
                    result=results,
                    tid=tid
                )
                db.session.add(api_result)
                db.session.commit()
                self.logger.debug(f"Saved result to APIResult for chat_thread_id {chat_thread_id}, tid {tid}: {results[:100]}...")
                return True
        except Exception as e:
            self.logger.error(f"Failed to save JSON to database: {e}")
            return False

    def make_query(self, q):
        if self.fromdate:
            q += f' fromdate: {self.fromdate}'
        if self.todate:
            q += f' todate: {self.todate}'
        if self.addedtoday:
            q += ' added:today'
        if self.sortby:
            q += f' sortby: {self.sortby}'
        return q

    def worker(self):
        while True:
            task = self.queue.get()
            if task is None:
                break
            q, chat_thread_id = task
            self.logger.info(f"Processing query: {q}")
            self.save_search_results(q, chat_thread_id)
            self.logger.info(f"Done with query: {q}")

    def execute_tasks(self, queries, chat_thread_id=None):
        unique_queries = list(dict.fromkeys(queries))
        self.logger.info(f"Reduced {len(queries)} queries to {len(unique_queries)} unique queries")

        workers = []
        for i in range(self.num_workers):
            process = multiprocessing.Process(target=self.worker)
            process.start()
            workers.append(process)

        for q in unique_queries:
            q = self.make_query(q)
            self.logger.debug(f"Queueing query: {q} for chat_thread_id {chat_thread_id}")
            self.queue.put((q, chat_thread_id))

        for process in workers:
            self.queue.put(None)

        for process in workers:
            process.join()

        self.logger.info("All worker processes completed.")

        # Trigger summarization script
        self.logger.info(f"Triggering openai_json_summ.py for chat_thread_id {chat_thread_id}")
        try:
            subprocess.run(["python", "openai_json_summ.py"], check=True, cwd=os.path.dirname(__file__))
            self.logger.info("Summary script completed successfully")
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to run summary script: {e}")
            return

        # Verify summaries are stored
        with app.app_context():
            summary_count = Summary.query.filter_by(chat_thread_id=chat_thread_id).count()
            self.logger.info(f"Found {summary_count} summaries for chat_thread_id {chat_thread_id}")
            if summary_count == 0:
                self.logger.error("No summaries found after summarization. Skipping refinement.")
                return

        # Trigger refinement script
        self.logger.info(f"Triggering llama_context_stream.py for chat_thread_id {chat_thread_id}")
        try:
            subprocess.run(
                ["python", "llama_context_stream.py", str(chat_thread_id)],
                check=True, cwd=os.path.dirname(__file__)
            )
            self.logger.info("Refinement script completed successfully")
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to run llama_context_stream.py: {e}")


def get_arg_parser():
    parser = argparse.ArgumentParser(description='Fetch from api.indiankanoon.org and save to DB', add_help=True)
    parser.add_argument('-l', '--loglevel', dest='loglevel', action='store', required=False, default='info', help='log level')
    parser.add_argument('-g', '--logfile', dest='logfile', action='store', required=False, default=None, help='log file')
    parser.add_argument('-s', '--sharedtoken', dest='token', action='store', required=True, help='api.ik shared token')
    parser.add_argument('-p', '--maxpages', type=int, dest='maxpages', action='store', default=1, help='max search result pages')
    parser.add_argument('-N', '--workers', type=int, dest='numworkers', action='store', default=5, help='num workers')
    parser.add_argument('-f', '--fromdate', dest='fromdate', action='store', required=False, help='from date in DD-MM-YYYY')
    parser.add_argument('-t', '--todate', dest='todate', action='store', required=False, help='to date in DD-MM-YYYY')
    parser.add_argument('-a', '--addedtoday', dest='addedtoday', action='store_true', default=False, help='documents added today')
    parser.add_argument('-S', '--sortby', dest='sortby', action='store', required=False, help='sort by (mostrecent|leastrecent)')
    return parser

def setup_logging(level, filename=None):
    leveldict = {'critical': logging.CRITICAL, 'error': logging.ERROR, 'warning': logging.WARNING, 'info': logging.INFO, 'debug': logging.DEBUG}
    loglevel = leveldict[level]
    logformat = '%(asctime)s: %(name)s: %(levelname)s %(message)s'
    dateformat = '%Y-%m-%d %H:%M:%S'
    if filename:
        logging.basicConfig(level=loglevel, format=logformat, datefmt=dateformat, filename=filename)
    else:
        logging.basicConfig(level=loglevel, format=logformat, datefmt=dateformat)

if __name__ == '__main__':
    parser = get_arg_parser()
    args = parser.parse_args()
    setup_logging(args.loglevel, args.logfile)
    ikapi = IKApi(args)

    with app.app_context():
        latest_thread = ChatThread.query.order_by(ChatThread.created_at.desc()).first()
        if not latest_thread:
            ikapi.logger.error('No chat threads found in the database!')
            sys.exit(1)

        chat_thread_id = latest_thread.id
        combinations = Combination_Keywords.query.filter_by(chat_thread_id=chat_thread_id).all()
        if not combinations:
            ikapi.logger.error(f'No combination keywords found for chat thread {chat_thread_id}!')
            sys.exit(1)

        queries = [combo.combination for combo in combinations]
        ikapi.logger.info(f"Found {len(queries)} combination keywords for thread {chat_thread_id}: {queries}")

    ikapi.execute_tasks(queries, chat_thread_id)