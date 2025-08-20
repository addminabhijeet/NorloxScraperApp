import tkinter as tk
from tkinter import messagebox, filedialog
from tkinter.ttk import Progressbar, Combobox
import threading, json, os
import shared
from pipeline import scrape_and_process_jobs
from classifier import load_config

# === Global Widgets ===
search_entry = None
search_history_dropdown = None
api_entry = None
api_window = None
output_label = None
status_label = None
start_btn = None
search_btn = None
progress = None
MAX_HISTORY = 5

# === Config Utilities ===
def save_config(data):
    with open("config.json", "w") as f:
        json.dump(data, f, indent=2)

def load_config_safe():
    try:
        return load_config()
    except:
        return {}

def update_search_history(new_keyword):
    config = load_config_safe()
    history = config.get("search_history", [])
    if new_keyword in history:
        history.remove(new_keyword)
    history.insert(0, new_keyword)
    config["search_history"] = history[:MAX_HISTORY]
    save_config(config)

# === Save API Key & Settings ===
def save_api_key():
    key = api_entry.get().strip()
    if not key:
        messagebox.showwarning("Input Error", "Enter a valid API key.")
        return
    config = load_config_safe()
    config["gemini_api_key"] = key
    config["output_folder"] = shared.output_folder or config.get("output_folder")
    save_config(config)
    messagebox.showinfo("Saved", "✅ API key saved.")
    api_window.destroy()

# === Prompt for API Key ===
def open_api_prompt():
    global api_entry, api_window
    if hasattr(open_api_prompt, "window") and open_api_prompt.window.winfo_exists():
        return
    api_window = tk.Toplevel(root)
    open_api_prompt.window = api_window
    api_window.title("Set Gemini API Key")
    api_window.geometry("400x180")

    tk.Label(api_window, text="Enter your Gemini API key:").pack(pady=12)
    api_entry = tk.Entry(api_window, width=50)
    api_entry.pack(pady=6)

    try:
        config = load_config()
        api_entry.insert(0, config.get("gemini_api_key", ""))
    except:
        pass

    tk.Button(api_window, text="Save Key", command=save_api_key).pack(pady=10)

# === Output Folder Selection ===
def select_output_folder():
    folder = filedialog.askdirectory(title="Select Output Folder")
    if folder:
        shared.output_folder = folder
        output_label.config(text=f"📂 {folder}", fg="green")
        config = load_config_safe()
        config["output_folder"] = folder
        save_config(config)

# === Stop / Exit ===
def stop_scraping_only():
    shared.stop_scraping = True
    status_label.config(text="⏹️ Stopping...", fg="orange")

def exit_app():
    shared.stop_scraping = True
    root.destroy()

# === Start Scraping ===
def start_scraping(search_url, mode="default"):
    def run():
        shared.stop_scraping = False
        update_ui(True)
        try:
            status_label.config(text="🔄 Scraping started...", fg="blue")
            total_scraped = scrape_and_process_jobs(search_url, progress, status_label)
            msg = "✅ Scraping completed" if not shared.stop_scraping else "⏹️ Scraping stopped"
            status_label.config(text=msg, fg="green" if not shared.stop_scraping else "orange")
            if not shared.stop_scraping:
                messagebox.showinfo("Done", f"Scraped {total_scraped} job(s) successfully.")
        except Exception as e:
            status_label.config(text="❌ Error", fg="red")
            messagebox.showerror("Error", str(e))
        finally:
            update_ui(False)

    keyword = search_entry.get().strip()
    config = load_config_safe()
    config["last_keyword"] = keyword
    config["scraping_mode"] = mode
    save_config(config)
    update_search_history(keyword)

    threading.Thread(target=run, daemon=True).start()

# === Search Action ===
def on_search_today():
    query = search_entry.get().strip()
    if not query:
        messagebox.showwarning("Missing Input", "Please enter a job search keyword.")
        return
    formatted = "+".join(query.split())
    url = f"https://www.dice.com/jobs?filters.postedDate=ONE&q={formatted}"
    start_scraping(url, mode="today")

def on_select_history(event):
    selected = search_history_dropdown.get()
    search_entry.delete(0, tk.END)
    search_entry.insert(0, selected)

# === UI State Control ===
def update_ui(scraping):
    state = "disabled" if scraping else "normal"
    start_btn.config(state=state)
    search_btn.config(state=state)
    progress["mode"] = "determinate"
    progress["value"] = 0

# === GUI Layout ===
root = tk.Tk()
root.title("Norlox Requirement Scraper")
root.geometry("460x520")

tk.Label(root, text="⚙️  Scrape Dice.com & Generate PDFs", font=("Helvetica", 14), pady=10).pack()

tk.Label(root, text="Enter job title / keywords:", font=("Helvetica", 11)).pack()
search_entry = tk.Entry(root, width=45)
search_entry.pack(pady=(6, 2))

search_history_dropdown = Combobox(root, width=42, state="readonly")
search_history_dropdown.pack(pady=(2, 6))
search_history_dropdown.bind("<<ComboboxSelected>>", on_select_history)

search_btn = tk.Button(root, text="Search by Today", command=on_search_today, width=28, height=2)
search_btn.pack(pady=4)

start_btn = tk.Button(root, text="Start Default Scraping", command=lambda: start_scraping("https://www.dice.com/jobs?filters.postedDate=ONE", mode="default"), width=28, height=2)
start_btn.pack(pady=6)

tk.Button(root, text="Select Output Folder", command=select_output_folder, width=22).pack(pady=4)
output_label = tk.Label(root, text="No folder selected", font=("Helvetica", 9), fg="red")
output_label.pack(pady=(2, 6))

status_label = tk.Label(root, text="", font=("Helvetica", 11), pady=8)
status_label.pack()

progress = Progressbar(root, orient="horizontal", length=260, mode="determinate", maximum=100)
progress.pack(pady=8)

tk.Button(root, text="Set API Key", command=open_api_prompt, width=15).pack(pady=4)
tk.Button(root, text="Stop Scraping", command=stop_scraping_only, width=15).pack(pady=4)
tk.Button(root, text="Exit", command=exit_app, width=10).pack(pady=4)

# === Load Settings from Config ===
try:
    config = load_config_safe()
    if "last_keyword" in config:
        search_entry.insert(0, config["last_keyword"])
    search_history = config.get("search_history", [])
    search_history_dropdown["values"] = search_history
    if "output_folder" in config and os.path.isdir(config["output_folder"]):
        shared.output_folder = config["output_folder"]
        output_label.config(text=f"📂 {shared.output_folder}", fg="green")
except:
    pass

root.mainloop()
  