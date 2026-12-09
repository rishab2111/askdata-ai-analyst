# Phase 7: Bring your own data

**Goal:** stop being a demo about one fake shop. Let anyone upload their own spreadsheet and ask it questions.

![Upload screen](../media/upload/01_upload.png)

## How to use it

1. In the sidebar, switch **Ask questions about** from **Demo** to **My files**.
2. Drop in one or more files (up to 10, 50 MB each). **Any file that holds a table works**, and the format is
   detected from the file's contents, so even a file with no extension is fine:

   | Kind | Formats |
   |---|---|
   | Spreadsheets | CSV, TSV, TXT, PSV, Excel (xlsx, xlsm, xls, xlsb: every sheet becomes a table), OpenDocument (ods) |
   | Data files | JSON, JSON lines, GeoJSON, XML, Parquet, Feather/Arrow, ORC |
   | Documents | Tables inside PDF, Word (docx), PowerPoint (pptx), HTML and Markdown files |
   | Databases & stats tools | SQLite (every table), Stata (dta), SAS (sas7bdat, xpt), SPSS (sav) |
   | Archives | ZIP (every file inside), .gz / .bz2 / .xz |

   Files that can't hold a table (images, audio, video, programs) get a clear message instead of an error.
   Pickle files are refused because opening one can run code.
   Or click **Try a sample: café sales** (`data/samples/cafe_sales.csv`, a deliberately messy export).
3. AskData shows what it built: tables, column types, what it cleaned, a preview, and suggested questions.
4. Ask anything. Each source keeps its own chat, so you can switch back to the demo store at any time.

![Your data is ready](../media/upload/02_data_ready.png)

## What you built

| File | What it does |
|---|---|
| `app/uploads.py` | Reads the files, cleans them, writes a private SQLite database, suggests starter questions |
| `app/agent.py` | `UPLOAD_PROMPT`: a second system prompt with no store-specific rules and no assumed currency |
| `app/guardrails.py` | The table allow-list now comes from the database being queried, not a fixed list |
| `ui/app.py` | Data-source switcher, upload screen, "your data is ready" overview, chat export |
| `scripts/make_sample_upload.py` | Generates the messy café sample file |
| `tests/test_uploads.py` | 11 tests: every format above, messy CSV, Excel sheets + JOIN, bad files, US vs Indian dates, guardrails, agent |

## Key concepts

1. **Real data is messy, so clean it before the LLM sees it.** "₹1,250", "12%" and "(30)" become numbers; any date format becomes `YYYY-MM-DD`; headers become `snake_case`; exact duplicate rows go. The user sees every fix in "What I cleaned up".
2. **03/01/2025: January or March?** The loader looks for proof in the data (a value like 15/01 can only be day-first, 01/15 only month-first). With no proof, it assumes day-first, the Indian convention. A test caught the first version getting this wrong.
3. **Context is the product.** The schema the LLM reads keeps each column's *original* header, its range and example values (`"amount" INTEGER -- original header "Amount (₹)"; 70 to 2,600`). That's what lets a small local model handle columns it has never seen.
4. **Don't assume.** The demo prompt knows the store's business rules and that money is in rupees. Someone else's file could be anything, so the upload prompt drops those rules. During testing the model still wrote "$" on a salary file, so the rule became explicit: no currency unless the header names one.
5. **Same safety, new data.** Uploaded tables go through the same parser-based guardrails, read-only connection, timeout and row limit. System tables (`sqlite_master`) are blocked, and files never leave the computer.

## Verified

- Café sample: "total amount by outlet" and "lowest-rated outlet" (Whitefield, 3.9) both match a direct database check.
- An Excel file with two sheets (`Staff`, `Payroll`): the agent joined them on `emp_id` and got the average salary per department exactly right.
- A PDF report plus a Word document: the agent joined the PDF's revenue table with the Word file's list of managers
  and got every regional total right.
- 66 tests pass, including one that builds a file in every supported format and checks it loads.

## Interview talking points

- "I generalised the agent from one known database to any uploaded file: schema inference, type cleaning, and a dataset-specific prompt."
- "The biggest accuracy lever wasn't the model, it was the schema context: original headers plus example values per column."
- "A test caught a real bug: 03/01/2025 was read as 1 March. Now the loader infers the date convention from the data itself."
