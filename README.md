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

## 4. Run the App
1. Make sure your virtual environment is active in your terminal.
2. Run the application:
   ```bash
   python app.py
   ```
3. Open `http://127.0.0.1:5000` in your browser. Press `Ctrl + C` (or `Cmd + C`) in the terminal to stop it.

---

## 5. GitHub Desktop Workflow

Whenever you make changes to the code:
1. **Pull latest changes:** Open GitHub Desktop, select the repository, and click **Fetch origin** then **Pull origin**.
2. **Review changes:** Make your edits in VS Code and save them. GitHub Desktop will automatically show you the modified files.
3. **Commit changes:** 
   - Type a short summary of your changes in the bottom-left summary box.
   - Click **Commit to main**.
4. **Push changes:** Click **Push origin** at the top right to send your updates to GitHub.