# SE480 Project Management Web App

## 1. Prerequisites
Install these tools:
- **Python** (version 3.x, check "Add Python to PATH" on Windows)
- **GitHub Desktop** (Download from [desktop.github.com](https://desktop.github.com/))
- **VS Code** (or another editor)

---

## 2. Clone the Repository
1. Click the green code button on the website.
2. Click open with Github desktop.
3. Clone the repo to any folder you like on your pc.

---

## 3. Set Up Virtual Environment & Dependencies
Open your terminal in vscode or (Command Prompt/PowerShell on Windows, Terminal on Mac), navigate to the cloned project folder, and run:

* **Windows:**
  ```bash
  python -m venv .venv
  .venv\Scripts\activate
  pip install -r requirements.txt
  ```

* **Mac:**
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

---

## 4. Configure and Set Up the Database
1. Install PostgreSQL and create a database named `kohinoor_db`.
2. Copy `.env.example` to `.env` and edit it (secret keys, `DATABASE_URL`). `.env` is git-ignored.
3. Create the tables and load demo data (flights plus a demo user `admin` / `admin`):
   ```bash
   flask --app app seed-db --count 2000
   ```
   Use `--clear` to replace existing flights. `flask --app app reset-db` drops and recreates
   every table (this deletes all data; needed after model changes since `create_all` will not alter existing tables).

---

## 5. Run the App
1. Make sure your virtual environment is active in your terminal.
2. Terminal 1, the web app:
   ```bash
   python app.py
   ```
3. Terminal 2, the background status poller (checks flight statuses every few minutes and creates alerts for favorited flights):
   ```bash
   python poller.py
   ```
   To trigger one poll cycle immediately (useful for demos): `flask --app app poll-once`.
4. Open `http://127.0.0.1:5000`, log in (or register), star some flights, and watch the alerts panel.

Press `Ctrl + C` (or `Cmd + C`) in each terminal to stop.

### Status provider
`PROVIDER_MODE=simulate` (default) drives statuses from each flight's times plus random delays, because the fictional airline does not exist in real data.
`PROVIDER_MODE=aviationstack` polls the real API (set `AVIATIONSTACK_KEY`) and only checks favorited flights to protect the small free quota.

---

## 6. GitHub Desktop Workflow

Whenever you make changes to the code:
1. **Pull latest changes:** Open GitHub Desktop, select the repository, and click **Fetch origin** then **Pull origin**.
2. **Review changes:** Make your edits in VS Code and save them. GitHub Desktop will automatically show you the modified files.
3. **Commit changes:** 
   - Type a short summary of your changes in the bottom-left summary box.
   - Click **Commit to main**.
4. **Push changes:** Click **Push origin** at the top right to send your updates to GitHub.