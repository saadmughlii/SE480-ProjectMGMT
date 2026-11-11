from flask import Flask, render_template

app = Flask(__name__)

@app.route("/")
def home():
    # Passes Python data to the HTML template
    return render_template("index.html", team_name="Alpha Code") 

if __name__ == "__main__":
    app.run(debug=True)
