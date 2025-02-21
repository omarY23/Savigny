from flask import Flask, request, jsonify
import os
from flask_cors import CORS

app = Flask(__name__)
CORS(app)
user_prompt = "" 

@app.route('/submit-prompt', methods=['POST'])
def submit_prompt():
    data = request.json
    prompt = data.get('prompt')
    user_prompt = prompt
    
    if not prompt:
        return jsonify({"error": "No prompt provided"}), 400


    return jsonify({"message": "Prompt received and processed successfully"}), 200



if __name__ == '__main__':
    app.run(debug=True)
