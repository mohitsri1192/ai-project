import os
from dotenv import load_dotenv
import mysql.connector
from openai import OpenAI

load_dotenv()

# Load MySQL credentials
db_config = {
    "host": os.getenv("MYSQL_HOST"),
    "user": os.getenv("MYSQL_USER"),
    "password": os.getenv("MYSQL_PASSWORD"),
    "database": os.getenv("MYSQL_DATABASE"),
}

# Connect to MySQL
connection = mysql.connector.connect(**db_config)
cursor = connection.cursor()

# OpenRouter client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url="https://openrouter.ai/api/v1"
)

# 🧠 Auto-fetch DB schema
def get_schema(cursor):
    schema = ""
    cursor.execute("SHOW TABLES;")
    tables = cursor.fetchall()
    for (table_name,) in tables:
        schema += f"\nTable `{table_name}`:\n"
        cursor.execute(f"DESCRIBE {table_name};")
        columns = cursor.fetchall()
        for col in columns:
            schema += f"  - {col[0]} ({col[1]})\n"
    return schema.strip()

schema_description = get_schema(cursor)

# Start the conversation
print("🤖 Ask your database anything (type 'exit' to quit):")

while True:
    user_input = input("🧑 You: ")
    if user_input.lower() in ["exit", "quit"]:
        print("👋 Goodbye!")
        break

    # System prompt includes the schema
    system_prompt = f"""
You are a helpful assistant that converts natural language to valid MySQL queries.
Only return SQL code without explanations.
The current database schema is:

{schema_description}
    """

    try:
        response = client.chat.completions.create(
            model="mistralai/mistral-7b-instruct",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input}
            ]
        )

        sql = response.choices[0].message.content.strip().strip("```sql").strip("```")
        print(f"\n🧠 SQL Generated:\n{sql}")

        # Execute and show result
        cursor.execute(sql)
        rows = cursor.fetchall()
        if not rows:
            print("📭 No results.")
        else:
            print("📄 Query Result:")
            for row in rows:
                print(row)

    except mysql.connector.Error as err:
        print("❌ MySQL Error:", err)
    except Exception as e:
        print("❌ Other Error:", e)