import argparse
import logging
import json
import http.client
import urllib.request
import urllib.parse
import urllib.error
import multiprocessing
import sys
import time
import os
import re
import subprocess
from sqlalchemy.exc import OperationalError

# from app import app, db
from models import APIResult, CombinationKeywords, CaseThread, Summary

def print_usage(progname):
    print(f"python {progname} -s token case_thread_id")

class IKApi:
    def __init__(self, args):
        self.logger = logging.getLogger('ikapi')
        self.headers = {'Authorization': f'Token {args.token}', 'Accept': 'application/json'}
        self.basehost = 'api.indiankanoon.org'
        self.queue = multiprocessing.Queue(20)
        self.num_workers = min(args.numworkers, 5)
        self.maxpages = args.maxpages
        self.addedtoday = args.addedtoday
        self.fromdate = args.fromdate
        self.todate = args.todate
        self.sortby = args.sortby

        if self.maxpages > 100:
            self.maxpages = 100

        from app import app, db
        with app.app_context():
            self.logger.debug("Initialized IKApi with database session")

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
                self.logger.warning(f'Error in call_api {url}: {e}')
                count += 1
                time.sleep(count * 1)
                continue
            if results is None or (isinstance(results, str) and re.match('error code:', results)):
                self.logger.warning(f'Error in call_api {url}: {results}')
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

    def save_search_results(self, q, case_thread_id, maxpages=None, limit=3):
        if maxpages is None:
            maxpages = self.maxpages

        pagenum = 0
        processed_count = 0
        docids = []
        responses = []

        while pagenum < maxpages and processed_count < limit:
            results = self.search(q, pagenum, self.maxpages)
            if not results:
                self.logger.warning(f'No results for query: {q}, pagenum: {pagenum}')
                break

            try:
                obj = json.loads(results)
            except json.JSONDecodeError as e:
                self.logger.error(f'Failed to parse JSON response: {e}')
                break

            if 'errmsg' in obj:
                self.logger.warning(f'Error: {obj["errmsg"]}, pagenum: {pagenum} q: {q}')
                break
            if 'docs' not in obj or len(obj['docs']) <= 0:
                break

            docs = obj['docs'][:limit - processed_count]
            self.logger.warning(f'Num results: {len(docs)} (limited to {limit - processed_count} remaining), pagenum: {pagenum} found: {obj.get("found", "unknown")} q: {q}')

            for doc in docs:
                if processed_count >= limit:
                    break
                docid = doc['tid']
                jsonstr = self.fetch_doc(docid)
                try:
                    d = json.loads(jsonstr)
                    if 'errmsg' in d:
                        self.logger.error(f'Error fetching doc {docid}: {d["errmsg"]}')
                        continue
                    responses.append((jsonstr, docid))
                    processed_count += 1
                except Exception as e:
                    self.logger.error(f'Error processing doc {docid}: {e}')
            pagenum += 1

        # Save results without retries
        try:
            from app import app, db
            with app.app_context():
                existing_tids = {r.tid for r in APIResult.query.filter_by(case_thread_id=case_thread_id).all()}
                seen_tids = set(existing_tids)
                unique_responses = []
                for response, tid in responses:
                    if tid not in seen_tids:
                        seen_tids.add(tid)
                        unique_responses.append((response, tid))
                        docids.append(tid)
                    else:
                        self.logger.debug(f"Skipped duplicate tid {tid} for case_thread_id {case_thread_id}")

                for response, tid in unique_responses:
                    self.logger.info(f'Saving response for tid {tid}')
                    if not self.save_json_to_db(response, case_thread_id, tid):
                        self.logger.error(f"Failed to save response for tid {tid} for query {q}")
                db.session.commit()
        except OperationalError as e:
            self.logger.error(f"Database error: {e}")
            if "SSL error" in str(e):
                self.logger.error("SSL error detected. Check RDS SSL configuration.")
            raise

        self.logger.info(f"Processed {len(docids)} unique docs for query '{q}'")
        return docids

    def save_json_to_db(self, results, case_thread_id, tid=None):
        try:
            from app import app, db
            with app.app_context():
                api_result = APIResult(
                    case_thread_id=case_thread_id,
                    result=results,
                    tid=tid
                )
                db.session.add(api_result)
                db.session.commit()
                self.logger.debug(f"Saved result to APIResult for case_thread_id {case_thread_id}, tid {tid}")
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
        from app import app, db
        with app.app_context():
            while True:
                task = self.queue.get()
                if task is None:
                    break
                q, case_thread_id = task
                self.logger.info(f"Processing query: {q}")
                self.save_search_results(q, case_thread_id)
                self.logger.info(f"Done with query: {q}")

    def execute_tasks(self, queries, case_thread_id):
        """
        Executes search tasks sequentially within the same process,
        eliminating the need for subprocesses.
        """
        unique_queries = list(dict.fromkeys(queries))
        self.logger.info(f"Executing {len(unique_queries)} unique queries sequentially...")

        for query in unique_queries:
            q = self.make_query(query)
            self.logger.info(f"Processing query: {q}")
            self.save_search_results(q, case_thread_id)
            self.logger.info(f"Done with query: {q}")


    def process(self, case_thread_id):
        from app import app, db
        with app.app_context():
            case_thread = db.session.get(CaseThread, case_thread_id)
            if not case_thread:
                self.logger.error(f"No case thread found for ID {case_thread_id}")
                return {"error": "Invalid case_thread_id"}

            self.logger.info(f"Checking status for case_thread_id {case_thread_id}: {case_thread.status}, api_fetched: {case_thread.api_fetched}")
            if case_thread.status == 'completed':
                self.logger.info(f"Case thread {case_thread_id} already processed (status: {case_thread.status}). Skipping pipeline.")
                return {"status": "already_completed"}

            if case_thread.api_fetched:
                self.logger.info(f"API already fetched for case_thread_id {case_thread_id}. Skipping API calls.")
            else:
                combinations = CombinationKeywords.query.filter_by(case_thread_id=case_thread_id).all()
                if not combinations:
                    self.logger.error(f"No combination keywords found for case thread {case_thread_id}!")
                    return {"error": "No combination keywords found"}

                queries = [combo.combination for combo in combinations]
                self.logger.info(f"Found {len(queries)} combination keywords: {queries}")

                self.execute_tasks(queries, case_thread_id)

                # Retry committing api_fetched
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        with app.app_context():
                            case_thread = db.session.get(CaseThread, case_thread_id)
                            case_thread.api_fetched = True
                            db.session.commit()
                            self.logger.info(f"Set api_fetched to True for case_thread_id {case_thread_id}")
                            break
                    except OperationalError as e:
                        self.logger.error(f"Attempt {attempt + 1}/{max_retries} failed to commit api_fetched: {e}")
                        if attempt == max_retries - 1:
                            raise
                        time.sleep(2 ** attempt)  # Exponential backoff: 2s, 4s, etc.

        # Trigger openai_json_summ.py
        self.logger.info(f"Triggering openai_json_summ.py for case_thread_id {case_thread_id}")
        try:
            subprocess.run(
                ["python", "openai_json_summ.py", str(case_thread_id)],
                check=True,
                timeout=600
            )
            self.logger.info("openai_json_summ.py completed successfully")
            return {"status": "success"}
        except subprocess.TimeoutExpired as e:
            self.logger.error(f"openai_json_summ.py timed out: {e}")
            return {"error": "openai_json_summ.py timed out"}
        except subprocess.CalledProcessError as e:
            self.logger.error(f"openai_json_summ.py failed: {e}")
            return {"error": "openai_json_summ.py failed"}

def get_arg_parser():
    parser = argparse.ArgumentParser(description='Fetch from api.indiankanoon.org and save to DB', add_help=True)
    parser.add_argument('-l', '--loglevel', dest='loglevel', action='store', required=False, default='info', help='log level')
    parser.add_argument('-g', '--logfile', dest='logfile', action='store', required=False, default=None, help='log file')
    parser.add_argument('-s', '--sharedtoken', dest='token', action='store', required=True, help='api.ik shared token')
    parser.add_argument('-p', '--maxpages', type=int, dest='maxpages', action='store', default=1, help='max search result pages')
    parser.add_argument('-N', '--numworkers', type=int, dest='numworkers', action='store', default=5, help='num workers')
    parser.add_argument('-f', '--fromdate', dest='fromdate', action='store', required=False, help='from date in DD-MM-YYYY')
    parser.add_argument('-t', '--todate', dest='todate', action='store', required=False, help='to date in DD-MM-YYYY')
    parser.add_argument('-a', '--addedtoday', dest='addedtoday', action='store_true', default=False, help='documents added today')
    parser.add_argument('-S', '--sortby', dest='sortby', action='store', required=False, help='sort by (mostrecent|leastrecent)')
    parser.add_argument('case_thread_id', type=int, help='ID of the case thread to process')
    return parser

def setup_logging(level, filename=None):
    leveldict = {'critical': logging.CRITICAL, 'error': logging.ERROR, 'warning': logging.WARNING, 'info': logging.INFO, 'debug': logging.DEBUG}
    loglevel = leveldict.get(level.lower(), logging.INFO)
    logformat = '%(asctime)s: %(name)s: %(levelname)s %(message)s'
    dateformat = '%Y-%m-%d %H:%M:%S'
    if filename:
        logging.basicConfig(level=loglevel, format=logformat, datefmt=dateformat, filename=filename)
    else:
        logging.basicConfig(level=loglevel, format=logformat, datefmt=dateformat)

if "--query" in sys.argv:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--query', type=str, required=True)
    parser.add_argument('--case_thread_id', type=int, required=True)
    parser.add_argument('--token', type=str, required=True)
    parser.add_argument('--maxpages', type=int, default=1)
    args, _ = parser.parse_known_args()

    class Args:
        def __init__(self):
            self.token = args.token
            self.maxpages = args.maxpages
            self.numworkers = 1
            self.addedtoday = False
            self.fromdate = None
            self.todate = None
            self.sortby = None

    ikapi = IKApi(Args())
    ikapi.save_search_results(args.query, args.case_thread_id)
    sys.exit(0)


if __name__ == "__main__":
    parser = get_arg_parser()
    args = parser.parse_args()
    setup_logging(args.loglevel, args.logfile)
    ikapi = IKApi(args)

    from app import app, db
    with app.app_context():
        result = ikapi.process(args.case_thread_id)
        print(json.dumps(result))

    if result.get("status") in ["success", "already_completed"]:
        sys.exit(0)
    else:
        sys.exit(1)