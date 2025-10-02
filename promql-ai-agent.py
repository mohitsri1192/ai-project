from flask import Flask, request, jsonify
import time
import datetime
import os
import requests
from openai import OpenAI
from dotenv import load_dotenv
from flask_cors import CORS

load_dotenv()
app = Flask(__name__)
CORS(app)

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url="https://openrouter.ai/api/v1"
)

def load_prompt(filepath):
    with open(filepath, "r") as file:
        return file.read()

query_prompt = load_prompt("promql_prompt.txt")
##MS summary_prompt = load_prompt("summary_prompt.txt")

def nl_to_promql(nl_query):
    start = time.time()
    messages = [
        {"role": "system", "content": query_prompt},
        {"role": "user", "content": nl_query}
    ]
    response = client.chat.completions.create(
        model="qwen/qwen3-coder:free",
        messages=messages,
        temperature=0.3,
        max_tokens=200,
    )
    duration = time.time() - start
    print(f"⏱️ nl_to_promql took {duration:.2f} seconds")
    return response.choices[0].message.content.strip()

def query_prometheus(promql_query, prometheus_url="http://34.93.137.19:9090"):
    start = time.time()
    url = f"{prometheus_url}/api/v1/query"
    response = requests.get(url, params={"query": promql_query})
    duration = time.time() - start
    print(f"⏱️ query_prometheus took {duration:.2f} seconds")
    return response.json()

def summarize_result(nl_query, promql, result):
    start = time.time()
    prompt = (
        "You are a Prometheus/Thanos expert and technical writer. Summarize the following Prometheus query result "
        "in simple and clear language for a human reader. Focus on trends, anomalies, or usage patterns. "
        "If the result includes byte values, convert them to human-readable formats (KB, MB, GB) where appropriate. "
        "Use approximate conversions: 1KB=1024 bytes, 1MB=1024KB, 1GB=1024MB.\n\n"
        "Examples:\n"
        "- 1048576 bytes = 1 MB\n"
        "- 1073741824 bytes = 1 GB\n\n"
        "User query: {nl_query}\n"
        "PromQL: {promql}\n"
        "Result: {result}\n"
        "Summary:"
    ).format(nl_query=nl_query, promql=promql, result=result)
    messages = [
        {"role": "system", "content": prompt}
    ]
    response = client.chat.completions.create(
        ##MS model="qwen/qwen3-coder:free",
        model="mistralai/mistral-7b-instruct",
        messages=messages,
        temperature=0.3,
        max_tokens=150,
        )
    duration = time.time() - start
    print(f"⏱️ summarize_result took {duration:.2f} seconds")
    return response.choices[0].message.content.strip()

@app.route("/query", methods=["POST"])
def query():
    data = request.json
    nl_query = data.get("query", "")
    prometheus_url = data.get("prometheus_url", "http://34.93.137.19:9090")
    if not nl_query:
        return jsonify({"error": "Missing 'query' in request"}), 400
    promql = nl_to_promql(nl_query)
    result = query_prometheus(promql, prometheus_url)
    # Format result for UI
    formatted = []
    if "data" in result and "result" in result["data"]:
        for entry in result["data"]["result"]:
            metric = entry.get("metric", {})
            value = entry.get("value", [])
            if len(value) == 2:
                ts = float(value[0])
                readable_time = datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')
                metric_value = value[1]
                formatted.append({
                    "metric": metric,
                    "time": readable_time,
                    "value": metric_value
                })
            else:
                formatted.append({
                    "metric": metric,
                    "value": value
                })
    else:
        formatted = result

    # Summarize in natural language
    summary = summarize_result(nl_query, promql, formatted)

    return jsonify({
        "promql": promql,
        "result": formatted,
        "summary": summary
    })

@app.route("/grafana/alerts", methods=["POST"])
def grafana_alerts():
    data = request.json
    nl_query = data.get("query", "")
    grafana_url = data.get("grafana_url", "https://grafana.intermesh.net")
    api_key = data.get("api_key") or os.getenv("GRAFANA_API_KEY")
    from_ts = data.get("from_ts")
    to_ts = data.get("to_ts")

    # Use LLM to extract labels only (not time)
    llm_prompt = (
        "Extract all label filters (like instance, env, job, etc.) from the user's alert query. "
        "Return as JSON, e.g.: {\"labels\": {\"env\": \"prod\", \"instance\": \"host-1\"}}\n"
        f"User query: {nl_query}"
    )
    messages = [
        {"role": "system", "content": llm_prompt},
    ]
    llm_response = client.chat.completions.create(
        model="qwen/qwen3-coder:free",
        messages=messages
    )
    try:
        params_json = llm_response.choices[0].message.content.strip()
        if params_json.startswith("```"):
            params_json = params_json.split('\n', 1)[1]
            if params_json.strip().endswith("```"):
                params_json = params_json.rsplit("```", 1)[0]
            params_json = params_json.strip()
        import json
        params = json.loads(params_json)
    except Exception as e:
        return jsonify({"error": f"LLM parsing failed: {e}", "llm_output": llm_response.choices[0].message.content}), 400

    labels = params.get("labels", {})

    now = int(time.time() * 1000)
    week_ago = now - 7 * 24 * 60 * 60 * 1000
    from_ts = from_ts or week_ago
    to_ts = to_ts or now

    grafana_params = {
        "type": "alert",
        "from": from_ts,
        "to": to_ts
    }
    grafana_params.update(labels)

    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    import urllib.parse
    query_string = urllib.parse.urlencode(grafana_params)
    converted_api_call = f"{grafana_url}/api/annotations?{query_string}"

    url = f"{grafana_url}/api/annotations"
    try:
        resp = requests.get(url, params=grafana_params, headers=headers, timeout=30)
        return jsonify({
            "converted_api_call": converted_api_call,
            "grafana_response": resp.json()
        })
    except Exception as e:
        return jsonify({
            "converted_api_call": converted_api_call,
            "error": str(e)
        }), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)