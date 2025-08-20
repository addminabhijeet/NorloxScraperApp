import re, time, json, os
from docx import Document
import shared
from scraper import (
    setup_driver, scroll_page, extract_job_links,
    get_job_description, format_job_block, save_lines_to_pdf
)

def scrape_and_process_jobs(base_url, progress_widget, status_widget):
    output_dir = shared.output_folder or os.getcwd()
    os.makedirs(output_dir, exist_ok=True)

    driver = setup_driver()
    driver.get(base_url)

    try:
        body = driver.find_element("tag name", "body").text
        total_pages = int(re.search(r"First\s+Back\s+1\s+of\s+(\d+)", body).group(1))
    except:
        total_pages = 1

    docx = Document()
    all_results, count = {}, 1
    estimated_total = total_pages * 20  # Estimate ~20 jobs per page
    progress_widget["maximum"] = estimated_total

    for p in range(1, total_pages + 1):
        if shared.stop_scraping:
            break
        driver.get(f"{base_url}&page={p}")
        scroll_page(driver)
        links = extract_job_links(driver)
        for link in links:
            if shared.stop_scraping:
                break
            text = get_job_description(driver, link)
            lines, data = format_job_block(text, count, docx)
            pdf_path = os.path.join(output_dir, f"requirement_{count}.pdf")
            save_lines_to_pdf(lines, pdf_path)
            all_results[f"Job {count}"] = data
            count += 1
            progress_widget["value"] = count
            status_widget.config(text=f"📄 Processed {count - 1} jobs...")
            progress_widget.update()
            time.sleep(5)

    driver.quit()
    if not shared.stop_scraping:
        docx.save(os.path.join(output_dir, "all_requirements.docx"))
        with open(os.path.join(output_dir, "gemini_responses.json"), "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2)
    return count - 1
