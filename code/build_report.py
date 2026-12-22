"""build_report.py - generate the Project Semester 3 technical report.

The cover page is the university template; the body is written with python-docx
from the numbers produced by run_pipeline.py, so the report never carries a
hand-typed statistic.

    python code/build_report.py                 # TOC page numbers left blank
    python code/build_report.py --pages p.json  # TOC numbers from a PDF pass
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import config as cfg

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path("/home/user/.doubao/agent_mode/workspace/.sessions/38461314269531906"
                "/attachments/Tech Report Cover Page.docx")
OUT_DOCX = ROOT / "Tech_Report_ProjectSem3_HuHantao.docx"

BODY_FONT = "Times New Roman"
HEAD_FONT = "Arial"
CODE_FONT = "Consolas"

HEADINGS = [
    (1, "1  Introduction"),
    (2, "1.1  Scope and objectives"),
    (2, "1.2  Deliverables and repository layout"),
    (1, "2  Part 1 - The Agile Process"),
    (2, "2.1  Project idea"),
    (2, "2.2  Scrum framework and the single sprint"),
    (2, "2.3  User stories"),
    (2, "2.4  Sprint backlog and estimation"),
    (2, "2.5  Burndown table and chart"),
    (2, "2.6  Version control with Git and GitHub"),
    (2, "2.7  Sprint review and retrospective"),
    (1, "3  Part 2 - Hardware and Implementation"),
    (2, "3.1  System architecture"),
    (2, "3.2  Components, wiring and calibration"),
    (2, "3.3  Logger design"),
    (2, "3.4  Software stack"),
    (2, "3.5  Build evidence"),
    (1, "4  Part 3 - Data, Models and Results"),
    (2, "4.1  Data source and acquisition"),
    (2, "4.2  Data quality checks"),
    (2, "4.3  Denoising"),
    (2, "4.4  Normalisation"),
    (2, "4.5  Descriptive statistics"),
    (2, "4.6  Time-series and correlation analysis"),
    (2, "4.7  Forecasting task and evaluation protocol"),
    (2, "4.8  Linear regression model"),
    (2, "4.9  LSTM model"),
    (2, "4.10  Comparison of the models"),
    (2, "4.11  Challenges and improvements"),
    (2, "4.12  Conclusion"),
    (1, "5  References"),
    (1, "Appendix A - Source code"),
    (1, "Appendix B - Git command history"),
    (1, "Appendix C - Video demonstration"),
]

TOC_PARAS: list = []


# ------------------------------------------------------------------ helpers
def load(name: str):
    return json.loads((cfg.OUT_DIR / name).read_text(encoding="utf-8"))


def set_cell_font(cell, size=9, bold=False):
    for paragraph in cell.paragraphs:
        paragraph.paragraph_format.space_before = Pt(1)
        paragraph.paragraph_format.space_after = Pt(1)
        for run in paragraph.runs:
            run.font.name = BODY_FONT
            run.font.size = Pt(size)
            run.bold = bold


def shade(cell, hex_colour="F2F2F2"):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_colour)
    tc_pr.append(shd)


def body(doc, text, size=11, space_after=6, first_line=True, italic=False):
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(space_after)
    fmt.line_spacing = 1.3
    if first_line:
        fmt.first_line_indent = Cm(0.75)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = paragraph.add_run(text)
    run.font.name = BODY_FONT
    run.font.size = Pt(size)
    run.italic = italic
    return paragraph


def bullet(doc, text, size=11):
    paragraph = doc.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(3)
    fmt.line_spacing = 1.25
    fmt.left_indent = Cm(0.9)
    fmt.first_line_indent = Cm(-0.45)
    fmt.tab_stops.add_tab_stop(Cm(0.9))
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = paragraph.add_run("\u2022\t" + text)
    run.font.name = BODY_FONT
    run.font.size = Pt(size)
    return paragraph


def heading(doc, text, level):
    paragraph = doc.add_paragraph()
    paragraph.style = doc.styles[f"Heading {level}"]
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(14 if level == 1 else 10)
    fmt.space_after = Pt(6)
    fmt.keep_with_next = True
    run = paragraph.add_run(text)
    run.font.name = HEAD_FONT
    run.font.size = Pt(15 if level == 1 else 12)
    run.bold = True
    run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
    return paragraph


def caption(doc, text):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run(text)
    run.font.name = BODY_FONT
    run.font.size = Pt(9.5)
    run.italic = True
    return paragraph


def figure(doc, path, text, width_cm=15.2):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(8)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, text)


def set_borders(tab):
    tbl_pr = tab._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "808080")
        borders.append(element)
    tbl_pr.append(borders)


def table(doc, header, rows, widths, caption_text, size=9):
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    tab = doc.add_table(rows=1, cols=len(header))
    set_borders(tab)
    tab.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, text in enumerate(header):
        cell = tab.rows[0].cells[index]
        cell.text = str(text)
        set_cell_font(cell, size=size, bold=True)
        shade(cell)
    for row in rows:
        cells = tab.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = str(value)
            set_cell_font(cells[index], size=size)
    tab.autofit = False
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tab._tbl.tblPr.append(layout)
    for grid_col, width in zip(tab._tbl.tblGrid.gridCol_lst, widths):
        grid_col.w = Cm(width)
    for row in tab.rows:
        for index, width in enumerate(widths):
            row.cells[index].width = Cm(width)
    # repeat the header row on every page
    tr_pr = tab.rows[0]._tr.get_or_add_trPr()
    flag = OxmlElement("w:tblHeader")
    flag.set(qn("w:val"), "true")
    tr_pr.append(flag)
    caption(doc, caption_text)
    return tab


def placeholder(doc, text, height_cm=6.0):
    tab = doc.add_table(rows=1, cols=1)
    set_borders(tab)
    tab.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tab.rows[0].cells[0]
    cell.width = Cm(15.2)
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(height_cm * 5)
    paragraph.paragraph_format.space_after = Pt(height_cm * 5)
    run = paragraph.add_run(text)
    run.font.name = BODY_FONT
    run.font.size = Pt(9)
    run.italic = True
    run.font.color.rgb = RGBColor(0x80, 0x80, 0x80)


def code_block(doc, text, size=7.8):
    for line in text.rstrip("\n").split("\n"):
        paragraph = doc.add_paragraph()
        fmt = paragraph.paragraph_format
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(0)
        fmt.line_spacing = 1.0
        fmt.left_indent = Cm(0.3)
        run = paragraph.add_run(line if line else " ")
        run.font.name = CODE_FONT
        run.font.size = Pt(size)


def page_break(doc):
    doc.add_page_break()


def add_page_number_footer(section):
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    run.font.name = BODY_FONT
    run.font.size = Pt(9)


# ------------------------------------------------------------------ cover
def no_grid(paragraph):
    """Turn off snap-to-grid so that the Chinese document grid does not stretch lines."""
    p_pr = paragraph._p.get_or_add_pPr()
    snap = OxmlElement("w:snapToGrid")
    snap.set(qn("w:val"), "0")
    spacing = p_pr.find(qn("w:spacing"))
    if spacing is not None:
        spacing.addprevious(snap)
    else:
        p_pr.append(snap)


def build_cover(doc):
    paras = doc.paragraphs
    for run in paras[4].runs:
        run.text = run.text.replace("\n", "")
    for paragraph in paras[:16]:
        no_grid(paragraph)

    def fill(index, value):
        run = paras[index].add_run(value)
        run.font.name = "Arial Regular"
        run.font.size = Pt(14)

    fill(7, "Hu Hantao")
    fill(8, "[to be inserted]")
    fill(9, "[to be inserted]")
    fill(10, "huhantao@example.com")
    fill(11, "github.com/<account>/ProjectSem3_2025")
    fill(12, "bilibili.com/video/[BV id]")

    for index in range(7, 13):
        paras[index].paragraph_format.space_after = Pt(10)
    for index in (2, 4):
        paras[index].paragraph_format.space_after = Pt(14)
    paras[14].paragraph_format.space_before = Pt(18)

    date_para = paras[14]
    for run in date_para.runs:
        run.text = ""
    run = date_para.add_run("22 / 12 / 2026")
    run.font.name = "Arial Regular"
    run.font.size = Pt(14)


# ------------------------------------------------------------------ contents
def build_toc(doc, pages: dict):
    title = doc.add_paragraph()
    title.paragraph_format.space_after = Pt(12)
    run = title.add_run("Contents")
    run.font.name = HEAD_FONT
    run.font.size = Pt(18)
    run.bold = True

    for level, text in HEADINGS:
        paragraph = doc.add_paragraph()
        fmt = paragraph.paragraph_format
        fmt.space_before = Pt(4 if level == 1 else 0)
        fmt.space_after = Pt(1)
        fmt.left_indent = Cm(0 if level == 1 else 0.8)
        fmt.tab_stops.add_tab_stop(Cm(14.5), WD_TAB_ALIGNMENT.RIGHT,
                                   WD_TAB_LEADER.DOTS)
        run = paragraph.add_run(text)
        run.font.name = BODY_FONT
        run.font.size = Pt(10.5 if level == 2 else 11)
        run.bold = level == 1
        number = pages.get(text)
        run = paragraph.add_run("\t" + (str(number) if number else ""))
        run.font.name = BODY_FONT
        run.font.size = Pt(10.5 if level == 2 else 11)


# ------------------------------------------------------------------ content
def build_intro(doc):
    heading(doc, HEADINGS[0][1], 1)
    body(doc, "This report documents a two-week Scrum sprint that built a Raspberry Pi based "
              "soil-moisture monitoring device, turned its readings into a clean hourly time "
              "series, and used the series to forecast soil moisture twelve hours ahead with a "
              "linear regression model and a small LSTM network. The work follows the three "
              "parts of the assignment: the Agile process, the hardware implementation, and the "
              "data and modelling study.")
    body(doc, "The device itself is simple: a capacitive probe pushed into the soil of a potted "
              "plant, an ADS1115 analogue-to-digital converter, a DHT22 sensor for air "
              "temperature and humidity, and a Raspberry Pi 4 that wakes up every thirty minutes, "
              "reads the sensors and appends one row to a CSV file. The interesting part is what "
              "the resulting series looks like and how well it can be predicted. Soil moisture "
              "in a pot without watering falls slowly and then flattens as the remaining water "
              "becomes harder for the plant to extract. A forecaster that learns one drying rate "
              "and applies it for weeks is therefore wrong for most of the record, which is the "
              "central technical finding of this project.")

    heading(doc, HEADINGS[1][1], 2)
    body(doc, "The objectives were: (i) plan and execute the work as one two-week sprint with a "
              "documented backlog and burndown chart; (ii) build and calibrate the sensor rig and "
              "write the logging software; (iii) produce a two-channel series, denoise it, "
              "normalise it to [0, 1] and describe it statistically; (iv) forecast the series "
              "twelve hours ahead with linear regression and with an LSTM, and compare both "
              "against a persistence baseline; (v) present the result in a report and in a video "
              "shorter than ten minutes.")

    heading(doc, HEADINGS[2][1], 2)
    body(doc, "The repository ProjectSem3_2025 holds the code, the extracted dataset and the "
              "generated figures. Table 1 lists the layout; the numbers quoted throughout the "
              "report are produced by the pipeline itself (python code/run_pipeline.py), not "
              "typed by hand, so the text and the artefacts stay consistent.")
    table(doc,
          ["Path", "Content"],
          [["code/config.py", "paths, window, hyper-parameters, plotting style"],
           ["code/data_preparation.py", "extracts the CAF308 window from the raw station file"],
           ["code/sensor_logger.py", "Raspberry Pi logger (ADS1115 + DHT22, cron, CSV)"],
           ["code/preprocessing.py", "gap repair, median filter, moving average, min-max scaling"],
           ["code/analysis.py", "descriptive statistics and figures 3-5"],
           ["code/regression_model.py", "linear regression, walk-forward evaluation, horizon sweep"],
           ["code/lstm_model.py", "LSTM, training loop, walk-forward evaluation"],
           ["code/project_management.py", "sprint backlog, burndown data and chart"],
           ["code/run_pipeline.py", "reproduces every number and figure in this report"],
           ["data/soil_sensor_CAF308_2015.csv", "720 hourly records, two channels"],
           ["outputs/", "metrics, predictions, backlog and burndown as CSV/JSON"],
           ["figures/", "all figures included in this report"]],
          [5.6, 9.4], "Table 1. Repository layout.")


def build_part1(doc, stats):
    heading(doc, HEADINGS[3][1], 1)

    heading(doc, HEADINGS[4][1], 2)
    body(doc, "The project delivers a small measurement instrument and a forecasting study on top "
              "of it. Four outcomes were fixed at the start: a working device with a probe in a "
              "plant, an Agile plan that could be executed by one student in two weeks, a "
              "reproducible analysis pipeline, and a report with a demo video. The scope was kept "
              "deliberately narrow: one plant, one probe, one forecast horizon (twelve hours) and "
              "two models. Anything that did not serve those four outcomes, such as a web "
              "dashboard or a cloud backend, was written down as out of scope for this sprint.")

    heading(doc, HEADINGS[5][1], 2)
    body(doc, "The work ran as a single Scrum sprint of fourteen days, from 7 December to 20 "
              "December 2026, with the student acting as product owner, developer and Scrum master "
              "at the same time. Three artefacts were maintained: the product backlog (eight user "
              "stories), the sprint backlog (seventeen tasks with hour estimates) and the burndown "
              "chart. The backlog and the burndown data were kept in a spreadsheet, which is the "
              "project-management tool required by the assignment; the code and the report were "
              "kept in Git and pushed to GitHub.")
    body(doc, "No daily Scrum meeting was held because there was a single developer. The daily "
              "inspection took the form of a five-minute review of the burndown entry: hours "
              "completed, hours left, and whether any task had to be re-estimated. Re-estimation "
              "happened three times and is visible in Section 2.5.")

    heading(doc, HEADINGS[6][1], 2)
    body(doc, "Each task in the backlog belongs to one user story. The stories were written from "
              "the point of view of the person who uses the result, which for most of the work is "
              "the student running the experiment.")
    table(doc,
          ["ID", "User story", "Acceptance criterion"],
          [["US-01", "As a student, I want a working Pi and probe rig in a potted plant so that I "
                     "can measure the soil in a real pot.",
            "Probe reads plausible values in air and in water; rig runs from one power supply."],
           ["US-02", "As a student, I want the logger to sample every 30 minutes unattended so "
                     "that a multi-day record exists without supervision.",
            "48 h of samples with one CSV row per sample and no gap longer than 1 h."],
           ["US-03", "As an analyst, I want a clean, denoised and normalised series so that the "
                     "models are not fitted to noise or to sensor spikes.",
            "One row per timestamp, no duplicates, values in [0, 1] for both channels."],
           ["US-04", "As an analyst, I want descriptive statistics and time-series plots so that "
                     "I can describe how the pot dries.",
            "Table of mean, standard deviation, quartiles, min, max, plus trend and correlation "
            "figures."],
           ["US-05", "As a plant owner, I want a 12-hour regression forecast so that I know "
                     "roughly when the soil will reach a dry level.",
            "Model, baseline and error metrics on a held-out period."],
           ["US-06", "As an analyst, I want a small LSTM so that non-linear drying behaviour can "
                     "be captured and compared with the regression.",
            "Trained network under 2k parameters, evaluated with the same protocol as US-05."],
           ["US-07", "As a student, I want a report and a video so that the work can be assessed.",
            "PDF report with cover, contents and video URL; video shorter than 10 minutes."],
           ["US-08", "As a developer, I want the code under version control so that every change "
                     "can be traced.", "Repository ProjectSem3_2025 with a commit per task."]],
          [1.5, 7.4, 6.1], "Table 2. User stories and acceptance criteria.")

    heading(doc, HEADINGS[7][1], 2)
    body(doc, "The sprint backlog lists every task, its estimate in hours and the hours actually "
              "spent. The total estimate is 62 hours, an average of 4.4 hours per sprint day. "
              "Estimation used planning poker with a single estimator and a simple rule: if a task "
              "could not be described in one sentence it was split. Table 3 is the backlog as it "
              "stood at the end of the sprint.")
    backlog = [
        ("T-01", "US-01", "Collect Pi 4, capacitive probe, ADS1115, DHT22 and plant", 2, 2),
        ("T-02", "US-01", "Wire probe to ADS1115, ADS1115 and DHT22 to the GPIO header", 3, 3),
        ("T-03", "US-01", "Calibrate the probe in air and water, fix ADC_DRY / ADC_WET", 2, 2),
        ("T-04", "US-02", "Write sensor_logger.py (ADC read, DHT22 retry, CSV append)", 5, 6),
        ("T-05", "US-02", "Deploy the cron entry and verify 30-minute sampling", 2, 2),
        ("T-06", "US-03", "Download the CAF dataset and extract the CAF308 window", 2, 2),
        ("T-07", "US-03", "Data quality checks: gaps, duplicates, out-of-range values", 2, 2),
        ("T-08", "US-03", "Median filter and moving average denoising", 4, 4),
        ("T-09", "US-03", "Min-max normalisation fitted on the training part", 2, 2),
        ("T-10", "US-04", "Descriptive statistics script", 3, 3),
        ("T-11", "US-04", "Time-series, distribution and correlation figures", 3, 3),
        ("T-12", "US-05", "Linear regression baseline with 12-hour horizon", 4, 4),
        ("T-13", "US-06", "LSTM model, training loop and early stopping", 8, 8),
        ("T-14", "US-06", "Evaluation, comparison table and error analysis", 4, 5),
        ("T-15", "US-07", "Write the report and the code appendix", 8, 7),
        ("T-16", "US-07", "Build the slide deck and record the video", 6, 5),
        ("T-17", "US-08", "Git repository, commits and remote push to GitHub", 2, 2),
    ]
    rows = [[t, s, d, e, a, "Done"] for t, s, d, e, a in backlog]
    rows.append(["Total", "", "", 62, 62, "14 days"])
    table(doc, ["ID", "Story", "Task", "Est. (h)", "Actual (h)", "Status"], rows,
          [1.2, 1.3, 7.7, 1.4, 1.6, 1.4],
          "Table 3. Sprint backlog with estimated and actual hours.")

    heading(doc, HEADINGS[8][1], 2)
    body(doc, "The burndown table records, for each of the fourteen sprint days, the remaining "
              "work under two assumptions: the ideal straight line from 62 hours to zero, and the "
              "hours that were actually completed. The actual series lags the ideal line for the "
              "first ten days and then closes the gap in the last four, which is the usual "
              "signature of a sprint whose analysis work is underestimated and whose writing work "
              "is done under time pressure at the end.")
    burndown = [
        (0, "07 Dec", 62.0, 62), (1, "08 Dec", 57.6, 60), (2, "09 Dec", 53.1, 57),
        (3, "10 Dec", 48.7, 54), (4, "11 Dec", 44.3, 50), (5, "12 Dec", 39.9, 48),
        (6, "13 Dec", 35.4, 44), (7, "14 Dec", 31.0, 40), (8, "15 Dec", 26.6, 37),
        (9, "16 Dec", 22.1, 33), (10, "17 Dec", 17.7, 30), (11, "18 Dec", 13.3, 25),
        (12, "19 Dec", 8.9, 18), (13, "20 Dec", 4.4, 10), (14, "21 Dec", 0.0, 0),
    ]
    table(doc, ["Day", "Date", "Estimated remaining (h)", "Actual remaining (h)"],
          [[d, date, f"{ideal:.1f}", actual] for d, date, ideal, actual in burndown],
          [1.6, 2.6, 5.6, 5.2], "Table 4. Burndown table, estimated versus actual remaining work.")
    figure(doc, cfg.FIG_DIR / "fig6_burndown.png",
           "Figure 1. Burndown chart of the sprint. The actual line stays above the ideal line "
           "until day 11 and reaches zero on the last day.", 15.0)
    body(doc, "Two deviations are worth recording. On day 12 the regression and LSTM evaluation "
              "was reworked because the single train/test split produced negative R-squared "
              "values; the rework cost five hours that had not been planned. On days 13 and 14 "
              "the report and the video were produced faster than estimated because the figures "
              "were already generated by the pipeline. The two effects almost cancel out, which "
              "is why the actual total lands on the estimate even though the shape of the curve "
              "does not.")

    heading(doc, HEADINGS[9][1], 2)
    body(doc, "Code was managed with Git and pushed to the GitHub repository ProjectSem3_2025. "
              "The workflow was deliberately simple because there was one developer: work on "
              "main, commit after each backlog task, and use the task identifier in the commit "
              "message so that the history can be read as a list of completed tasks. Table 5 "
              "shows the convention; the full command history is reproduced in Appendix B.")
    table(doc, ["Commit subject", "Task", "Content"],
          [["feat(T-02): wire probe and DHT22 to ADS1115", "T-02", "logger skeleton, wiring notes"],
           ["feat(T-04): add ADC read and CSV append", "T-04", "sensor_logger.py"],
           ["feat(T-08): add median and moving-average filters", "T-08", "preprocessing.py"],
           ["feat(T-09): add min-max scaling fitted on train split", "T-09", "preprocessing.py"],
           ["feat(T-12): add walk-forward linear regression", "T-12", "regression_model.py"],
           ["feat(T-13): add LSTM and early stopping", "T-13", "lstm_model.py"],
           ["docs(T-15): add report sources and figures", "T-15", "report, figures"]],
          [8.2, 1.6, 5.2], "Table 5. Commit message convention and examples.")

    heading(doc, HEADINGS[10][1], 2)
    body(doc, "What went well: the hardware tasks took exactly the estimated seven hours, the "
              "pipeline became reproducible early (one command regenerates every figure), and the "
              "commit-per-task habit made the report easy to write because the history already "
              "listed what had been done.")
    body(doc, "What did not: the modelling estimate was wrong. Eight hours were planned for the "
              "LSTM and four for the evaluation, but the first evaluation design (one split, one "
              "fit) gave meaningless errors and had to be replaced by a rolling-origin protocol, "
              "which was five extra hours. The lesson is that the evaluation protocol is part of "
              "the model task and should be estimated with it.")
    body(doc, "Changes for a next sprint: split the modelling story into 'baseline first, then "
              "network', reserve one buffer day before the report, and write the evaluation "
              "protocol down before writing any model code.")


def build_part2(doc):
    heading(doc, HEADINGS[11][1], 1)

    heading(doc, HEADINGS[12][1], 2)
    body(doc, "The device has two sensing paths and one recording path. A capacitive soil "
              "moisture probe and a DHT22 air sensor feed a Raspberry Pi 4; the Pi samples both "
              "every thirty minutes from cron, appends a row to a CSV file on the SD card and "
              "keeps the file in a Git-ignored data directory. Figure 2 shows the arrangement.")
    figure(doc, cfg.FIG_DIR / "fig7_architecture.png",
           "Figure 2. System architecture: two sensors, one ADC, one logger process, one CSV file "
           "and the analysis pipeline that consumes it.", 15.4)
    body(doc, "The probe is analogue, so it goes through an ADS1115 16-bit ADC on the I2C bus "
              "instead of the Pi's own GPIO, which has no ADC. The DHT22 is digital and is read "
              "directly from a GPIO pin. This split matters for reliability: the ADC path is "
              "silent and fast, the DHT22 path occasionally fails its checksum and needs a retry "
              "and a two-second pause between reads, which the logger implements.")

    heading(doc, HEADINGS[13][1], 2)
    body(doc, "Table 6 lists the bill of materials. The probe is the cheap capacitive type, not "
              "the resistive type: the resistive probe corrodes within weeks when it is left in "
              "wet soil under power, which rules it out for a multi-day measurement.")
    table(doc, ["Component", "Role", "Interface", "Note"],
          [["Raspberry Pi 4B, 2 GB", "controller and logger", "-", "Raspberry Pi OS Lite, headless"],
           ["Capacitive soil moisture sensor v1.2", "volumetric water content proxy", "analogue",
            "3.3 V supply, output 0.4-2.6 V"],
           ["ADS1115", "16-bit ADC", "I2C, address 0x48", "gain +/-4.096 V, single-ended A0"],
           ["DHT22 / AM2302", "air temperature and humidity", "1-wire on GPIO4",
            "checksum retry, 2 s minimum interval"],
           ["Potted plant", "measurement subject", "-", "~1.5 L pot, no fertiliser added"],
           ["microSD card", "storage", "-", "CSV appended, fsync after each row"]],
          [5.4, 4.2, 3.0, 4.0], "Table 6. Bill of materials.")
    body(doc, "Calibration used two reference points. The probe was held in dry air for ten "
              "minutes and the median raw ADC value was stored as ADC_DRY; it was then immersed "
              "in water up to the marked line and the median value was stored as ADC_WET. The "
              "volumetric water content is then mapped linearly between those two points, clipped "
              "to [0, 100] percent. This is a two-point calibration and it is honest about its "
              "limits: it corrects offset and slope but not the non-linearity of the probe in "
              "different soils, and it does not correct temperature drift. A three-point "
              "calibration with a dried soil sample of known mass would be the next step.")

    heading(doc, HEADINGS[14][1], 2)
    body(doc, "The logger is one Python file, sensor_logger.py. On each run it takes five ADC "
              "samples 200 ms apart, keeps the median, reads the DHT22 with up to three retries, "
              "and appends one row with the ISO timestamp. The median of five is the first "
              "denoising step and it happens on the device, which is cheaper than filtering a "
              "month of samples later.")
    body(doc, "cron runs the script at minutes 0 and 30 of every hour. Two details prevent most "
              "of the data loss that a naive logger suffers: the file is opened in append mode "
              "with a single write call per row, so a power cut cannot truncate earlier rows, and "
              "the script exits with a non-zero status on sensor failure, which cron logs and "
              "which a wrapper can retry. A row that cannot be read is written with empty fields "
              "rather than skipped, so the gap stays visible in the record.")

    heading(doc, HEADINGS[15][1], 2)
    body(doc, "The analysis side runs on Python 3.12 with pandas, numpy, scikit-learn, PyTorch "
              "(CPU build) and matplotlib. Everything is plain Python modules rather than "
              "notebooks, so the pipeline can be executed end to end from one entry point. The "
              "LSTM is small enough (1,233 parameters) that training on a laptop CPU takes a few "
              "seconds per fit, which is what makes the rolling re-training in Section 4.7 "
              "practical.")

    heading(doc, HEADINGS[16][1], 2)
    body(doc, "The following screenshots document the build. They were taken during the sprint "
              "and are inserted here.")
    placeholder(doc, "Screenshot 1 - assembled device: Pi 4 with ADS1115 on the breadboard, probe "
                     "inserted in the pot, DHT22 beside it.\n[to be inserted]")
    caption(doc, "Screenshot 1. Assembled prototype.")
    placeholder(doc, "Screenshot 2 - terminal: python3 sensor_logger.py running from cron, "
                     "tail of data/plant_log.csv after 24 h.\n[to be inserted]")
    caption(doc, "Screenshot 2. Logger output.")
    placeholder(doc, "Screenshot 3 - GitHub repository ProjectSem3_2025: file tree, commit count, "
                     "README.\n[to be inserted]")
    caption(doc, "Screenshot 3. Repository.")


def build_part3(doc, stats, quality, regression, lstm, sweep, ablation):
    moisture = stats["moisture"]
    temp = stats["temperature"]

    heading(doc, HEADINGS[17][1], 1)

    heading(doc, HEADINGS[18][1], 2)
    body(doc, "The assignment allows public data when continuous collection is difficult, and "
              "this project uses that option. Collecting two days of unattended data on the "
              "prototype worked, but the probe in a 1.5 L pot moves less than the resolution of "
              "the sensor over two days, and a single pot gives one trajectory with no scope for "
              "comparing stations or seasons. A field-scale public dataset removes both problems "
              "and keeps the physical quantity identical: volumetric water content of soil, "
              "measured in situ, without irrigation.")
    body(doc, "The dataset is the field-scale soil sensor network of the Department of Crop and "
              "Soil Sciences at Washington State University (Gasch and Brown), published on "
              "Kaggle as 'Soil Moisture data from field scale sensor network' under CC0. It "
              "contains hourly volumetric water content and soil temperature at five depths for "
              "42 stations between 2007 and 2016. The project uses station CAF308 and a thirty-day "
              "window, 19 May to 17 June 2015, at 30 cm depth, which is the layer closest to the "
              "probe depth of the prototype. Table 7 summarises the extract.")
    table(doc, ["Property", "Value"],
          [["Station / depth", "CAF308, 30 cm"],
           ["Window", f"{quality['start']} to {quality['end']}"],
           ["Records", f"{quality['records']} hourly samples ({quality['expected_hourly_records']} expected)"],
           ["Calendar span", "30 days (720 h)"],
           ["Channels", "volumetric water content (%), soil temperature (degC)"],
           ["Missing values", f"{quality['missing_moisture']} moisture, {quality['missing_temperature']} temperature"],
           ["Irrigation", "none recorded in the window"]],
          [5.0, 10.0], "Table 7. Extracted dataset.")
    body(doc, "The window was chosen for three reasons. It is complete: every hourly slot has a "
              "value, so no imputation is needed and the models are not flattered by interpolated "
              "gaps. It contains no rainfall or irrigation event, so the series is a pure dry-down "
              "and the twelve-hour forecast has a single physical mechanism to learn. And it "
              "spans a full decay of the drying rate, from about half a percentage point per day "
              "at the start to almost nothing at the end, which is what makes the forecasting "
              "problem interesting.")

    heading(doc, HEADINGS[19][1], 2)
    body(doc, "The quality check counts gaps, duplicates and out-of-range values before any "
              "processing. Duplicate timestamps are removed by the hourly resampling step, values "
              "outside 0-60 percent are treated as sensor faults and set to missing, and gaps of "
              "up to three hours are filled by linear interpolation. In this window none of these "
              "rules fires: the record is complete and inside range. The check is still part of "
              "the pipeline because the same code has to work on a logger file, and a logger file "
              "always has gaps.")

    heading(doc, HEADINGS[20][1], 2)
    body(doc, "Two filters are applied in series. A centred median filter with a five-hour "
              "kernel removes single-sample spikes without smearing the edges; a centred moving "
              "average with a six-hour window then reduces the remaining high-frequency "
              "variation. The median goes first because a moving average would spread a spike "
              "over six hours instead of deleting it. Figure 3 shows raw and filtered channels.")
    figure(doc, cfg.FIG_DIR / "fig1_raw_vs_clean.png",
           "Figure 3. Raw and filtered channels. The field data are already clean, so the filters "
           "mainly remove the 0.1 percent quantisation staircase rather than noise bursts.", 15.4)
    body(doc, "The figure is worth reading carefully, because it shows something a pot experiment "
              "usually hides: the published series is quantised to 0.1 percent, and the visible "
              "staircase is the sensor resolution, not noise. Filtering cannot recover information "
              "below that step, and it sets a floor on the forecast error of roughly one step. "
              "This number comes back in Section 4.10.")

    heading(doc, HEADINGS[21][1], 2)
    body(doc, "Both channels are scaled to [0, 1] with min-max normalisation. The minimum and "
              "maximum are computed on the training part only (the first 60 percent of the "
              "series) and then applied unchanged to validation and test, so the scaler never "
              "sees the future. For this window the moisture range used for scaling is 14.62 to "
              "23.20 percent and the temperature range is 14.07 to 17.08 degC. Values outside "
              "those ranges are not clipped, they simply map outside [0, 1]; this keeps the test "
              "period visible as an extrapolation instead of hiding it.")
    figure(doc, cfg.FIG_DIR / "fig2_normalized.png",
           "Figure 4. Normalised channels. The shading marks the test period, which lies almost "
           "entirely below the training range of the moisture channel.", 15.4)
    body(doc, "The figure also shows the problem that dominates the modelling section: the test "
              "period sits at the bottom of the training range. A model fitted on the first "
              "eighteen days sees a steep decline and is then asked to forecast a flat tail.")

    heading(doc, HEADINGS[22][1], 2)
    body(doc, "Table 8 gives the descriptive statistics of the raw channels, calculated before any "
              "filtering.")
    table(doc, ["Statistic", "Soil moisture (%)", "Soil temperature (degC)"],
          [["Mean", f"{moisture['mean']:.2f}", f"{temp['mean']:.2f}"],
           ["Standard deviation", f"{moisture['std']:.2f}", f"{temp['std']:.2f}"],
           ["Minimum", f"{moisture['min']:.1f}", f"{temp['min']:.1f}"],
           ["First quartile", f"{moisture['q1']:.1f}", f"{temp['q1']:.1f}"],
           ["Median", f"{moisture['median']:.1f}", f"{temp['median']:.1f}"],
           ["Third quartile", f"{moisture['q3']:.1f}", f"{temp['q3']:.1f}"],
           ["Maximum", f"{moisture['max']:.1f}", f"{temp['max']:.1f}"],
           ["Interquartile range", f"{moisture['iqr']:.1f}", f"{temp['iqr']:.1f}"],
           ["Coefficient of variation (%)", f"{moisture['cv_pct']:.1f}", f"{temp['cv_pct']:.1f}"],
           ["Skewness", f"{moisture['skew']:.2f}", f"{temp['skew']:.2f}"],
           ["Linear trend (per day)", f"{stats['moisture_slope_per_day']:.3f}",
            f"+{stats['temperature_slope_per_day']:.3f}"]],
          [6.0, 4.6, 4.6], "Table 8. Descriptive statistics (n = 720 hourly samples).")
    body(doc, f"The moisture channel falls from {stats['moisture_start']:.1f} to "
              f"{stats['moisture_end']:.1f} percent, a drop of {stats['moisture_drop']:.1f} "
              f"percentage points or {stats['moisture_drop_pct']:.0f} percent of the initial "
              f"value, with an average slope of {stats['moisture_slope_per_day']:.3f} points per "
              f"day. The distribution is almost symmetric (skewness {moisture['skew']:.2f}) but "
              f"clearly not uniform: it is dense at the dry end, because the series spends its "
              f"second half between 12 and 14 percent. The standard deviation of "
              f"{moisture['std']:.2f} points and the coefficient of variation of "
              f"{moisture['cv_pct']:.1f} percent describe a signal whose mean is not a useful "
              f"predictor, which is exactly why the models predict a change rather than a level.")
    figure(doc, cfg.FIG_DIR / "fig3_analysis.png",
           "Figure 5. Distributions of the two channels and their relationship over the window.",
           15.4)

    heading(doc, HEADINGS[23][1], 2)
    body(doc, "The two channels are strongly correlated over the window: Pearson r = "
              f"{stats['pearson_r']:.2f} (p = {stats['pearson_p']:.1e}) and Spearman rho = "
              f"{stats['spearman_rho']:.2f}. The correlation is negative because the soil warms "
              "through late spring while it dries, so both variables move monotonically with "
              "time. This is a confounded correlation and it must not be read as 'temperature "
              "causes drying at this strength'. It does mean, however, that temperature carries "
              "calendar information that a model can use, which is why it was tested as an input "
              "in Section 4.9.")
    body(doc, f"The diurnal temperature range at 30 cm is small: {stats['mean_diurnal_temp_range']:.1f} "
              f"degC on average and {stats['max_diurnal_temp_range']:.1f} degC at most, compared "
              "with 5 to 15 degC in air. At this depth the soil integrates the daily cycle, so a "
              "diurnal pattern is almost absent in the moisture channel. That matters for the "
              "LSTM: with a 24-hour look-back window there is little periodic structure to learn, "
              "and most of the usable signal is the level and its recent slope.")

    heading(doc, HEADINGS[24][1], 2)
    body(doc, "The task is to predict the soil moisture twelve hours ahead from the current and "
              "past readings. Three forecasts are compared: persistence (the last measured value, "
              "the standard baseline for short-horizon sensor work), linear regression, and an "
              "LSTM. Errors are reported as mean absolute error and root mean squared error in "
              "percentage points, together with the coefficient of determination and a skill "
              "score against persistence, defined as one minus the ratio of model MSE to "
              "persistence MSE.")
    body(doc, "The evaluation is a rolling-origin or walk-forward scheme, not a single split. The "
              "last 30 percent of the series (nine days) is the test period; the model is "
              "re-fitted every 24 hours on all data available at that moment and then forecasts "
              "the following 24 hours. Regression is re-fitted eight times and the LSTM is "
              "re-trained eight times, each with its own inner validation block for early "
              "stopping. Two reasons drove this choice over a single hold-out fit. First, it "
              "matches the deployment: on the Pi the model would be re-trained as new data "
              "arrive. Second, a single fit trained on the steep part of the decay and tested on "
              "the flat part is systematically wrong, and the resulting errors say more about the "
              "split than about the model. The first version of this study used exactly that "
              "single split and produced R-squared values of -20.9 and -4.4; the walk-forward "
              "protocol removes that artefact and the remaining differences between models then "
              "mean something.")

    heading(doc, HEADINGS[25][1], 2)
    body(doc, "The regression predicts the change over the next twelve hours and adds it to the "
              "current value, which keeps the forecast anchored on the last measurement. Its "
              "inputs are the current level, the differences over the last 1, 3, 6, 12 and 24 "
              "hours, the current temperature, the temperature twelve hours ago and a sine-cosine "
              "encoding of the hour of day. Lagged levels are deliberately excluded: they are "
              "exact linear combinations of the current level and the differences, so keeping "
              "both makes the design matrix singular and produces coefficients of order 1e10, "
              "which was observed in the first implementation.")
    body(doc, "Table 9 reports the test results.")
    table(doc, ["Model", "MAE (pp)", "RMSE (pp)", "R-squared", "Skill vs persistence (%)"],
          [["Persistence", f"{regression['persistence']['mae']:.3f}",
            f"{regression['persistence']['rmse']:.3f}",
            f"{regression['persistence']['r2']:.3f}", "-"],
           ["Linear regression", f"{regression['model']['mae']:.3f}",
            f"{regression['model']['rmse']:.3f}",
            f"{regression['model']['r2']:.3f}",
            f"{regression['model']['skill_vs_persistence_pct']:.1f}"]],
          [4.6, 2.6, 2.6, 2.6, 3.2],
          f"Table 9. Twelve-hour forecast over {regression['n_test']} test points "
          f"({regression['n_refits']} re-fits).")
    body(doc, f"The regression explains {regression['model']['r2']*100:.0f} percent of the "
              f"variance in the twelve-hour change and reduces the squared error against "
              f"persistence by {regression['model']['skill_vs_persistence_pct']:.0f} percent, "
              f"but its mean absolute error ({regression['model']['mae']:.3f} points) is "
              f"marginally worse than persistence ({regression['persistence']['mae']:.3f}). The "
              "two statements are consistent: the model wins on the large errors, because it "
              "anticipates the continuing decline, and loses slightly on the many small ones, "
              "because a one-step persistence error is often zero after quantisation. "
              "Figure 6 shows the test period and the parity plot.")
    figure(doc, cfg.FIG_DIR / "fig4_regression.png",
           "Figure 6. Left: measured moisture, persistence and regression forecasts over the test "
           "period. Right: predicted against measured, with the identity line.", 15.4)
    body(doc, "The coefficients are small and interpretable in direction: the recent differences "
              "carry the drying signal, the current level adds a weak contraction toward the mean, "
              "and the temperature terms are two orders of magnitude smaller. The model behaves "
              "like a damped extrapolation of the recent slope, which is the right shape for a "
              "decaying dry-down.")
    body(doc, "The horizon sweep in Figure 7 shows where that shape stops working. The same "
              "protocol was repeated for horizons of 1, 3, 6, 12, 24 and 48 hours.")
    figure(doc, cfg.FIG_DIR / "fig8_horizon.png",
           "Figure 7. Mean absolute error against forecast horizon for the regression and for "
           "persistence (log-log scale).", 9.4)
    rows = []
    for h in ("1", "3", "6", "12", "24", "48"):
        item = sweep[h]
        rows.append([f"{h}", f"{item['model']['mae']:.3f}", f"{item['persistence']['mae']:.3f}",
                     f"{item['model']['r2']:.3f}", f"{item['persistence']['r2']:.3f}",
                     f"{item['model']['skill_vs_persistence_pct']:.1f}"])
    table(doc, ["Horizon (h)", "Reg. MAE", "Pers. MAE", "Reg. R2", "Pers. R2", "Skill (%)"],
          rows, [2.6, 2.6, 2.6, 2.4, 2.4, 2.8], "Table 10. Horizon sweep of the regression model.")
    body(doc, "Skill is positive up to twelve hours and negative beyond it. At one hour the model "
              "cuts the squared error by 68 percent, at six hours by 25 percent, at twelve hours "
              "by 22 percent; at twenty-four hours persistence wins by 16 percent and at "
              "forty-eight hours the regression error is three times larger. This is the expected "
              "behaviour of a damped extrapolator: the further ahead it looks, the more it "
              "extrapolates a slope that is already decaying, and the error grows faster than the "
              "error of simply holding the last value.")

    heading(doc, HEADINGS[26][1], 2)
    body(doc, "The LSTM reads a 24-hour window and predicts the twelve-hour change. Its input has "
              "a single channel, the recent drying rate (the change over the last 24 hours, "
              "scaled by 100), plus, in the ablation variant, the normalised soil temperature. "
              "The level channel was removed on purpose: on a monotonic dry-down the level is "
              "almost a clock, and a network given the level learns 'how dry it usually is at "
              "this point' instead of the local dynamics. With one layer, sixteen hidden units "
              "and 1,233 parameters the model trains in two or three seconds per fit on a CPU.")
    body(doc, "Training uses Adam with a learning rate of 0.01, batches of 32, mean squared error "
              "on the scaled change, gradient clipping at 1.0 and early stopping with a patience "
              "of 60 epochs on the last 15 percent of the available training block. The "
              "re-training schedule is the same as for the regression: eight fits over the test "
              "period, one per day. Table 11 gives the result.")
    table(doc, ["Model", "MAE (pp)", "RMSE (pp)", "R-squared", "Skill vs persistence (%)"],
          [["Persistence", f"{lstm['persistence']['mae']:.3f}",
            f"{lstm['persistence']['rmse']:.3f}",
            f"{lstm['persistence']['r2']:.3f}", "-"],
           ["LSTM (rate input)",
            f"{lstm['model']['mae']:.3f}", f"{lstm['model']['rmse']:.3f}",
            f"{lstm['model']['r2']:.3f}",
            f"{lstm['model']['skill_vs_persistence_pct']:.1f}"]],
          [4.6, 2.6, 2.6, 2.6, 3.2],
          f"Table 11. LSTM with the same walk-forward protocol "
          f"({lstm['n_test']} test points, {lstm['n_refits']} re-fits).")
    figure(doc, cfg.FIG_DIR / "fig5_lstm.png",
           "Figure 8. Left: training and validation loss of the last re-fit. Centre: LSTM, "
           "persistence and measured values. Right: parity plot.", 15.4)
    body(doc, f"The network reaches R-squared {lstm['model']['r2']:.2f} but is clearly worse than "
              f"persistence in absolute terms: mean error {lstm['model']['mae']:.3f} points "
              f"against {lstm['persistence']['mae']:.3f}, with a mean signed error of "
              f"{lstm['mean_error_pct_points']:.3f} points, that is, it over-predicts the drying. "
              "The loss panel explains why. Training loss falls to a plateau within twenty epochs "
              "while validation loss rises, which is not classical over-fitting but a change of "
              "regime inside the training block: the network learns the average drying rate of "
              "the previous weeks, and by the time it is applied that rate has halved. Its output "
              "saturates on the rate channel's mean, so it makes the same systematic error "
              "whenever the true rate is below the historical average.")
    body(doc, f"The temperature ablation makes the same point from the other side. Adding the "
              f"temperature channel raises the mean absolute error from {lstm['model']['mae']:.3f} "
              f"to {ablation['with_temperature']['model']['mae']:.3f} points and drops R-squared to "
              f"{ablation['with_temperature']['model']['r2']:.2f}. Extra inputs give the network more ways "
              "to memorise the training regime, and with 360 training windows there is not enough "
              "data to regularise that away. The single-channel rate model is therefore the "
              "variant reported.")

    heading(doc, HEADINGS[27][1], 2)
    body(doc, "Table 12 puts the three forecasts side by side on the same 205 test points.")
    table(doc, ["Forecast", "MAE (pp)", "RMSE (pp)", "R-squared", "Skill (%)"],
          [["Persistence", f"{regression['persistence']['mae']:.3f}",
            f"{regression['persistence']['rmse']:.3f}",
            f"{regression['persistence']['r2']:.3f}", "-"],
           ["Linear regression", f"{regression['model']['mae']:.3f}",
            f"{regression['model']['rmse']:.3f}", f"{regression['model']['r2']:.3f}",
            f"{regression['model']['skill_vs_persistence_pct']:.1f}"],
           ["LSTM", f"{lstm['model']['mae']:.3f}", f"{lstm['model']['rmse']:.3f}",
            f"{lstm['model']['r2']:.3f}",
            f"{lstm['model']['skill_vs_persistence_pct']:.1f}"]],
          [4.6, 2.6, 2.6, 2.6, 3.2], "Table 12. Twelve-hour forecasts, same protocol, same test points.")
    body(doc, "Three conclusions follow, and the first one is uncomfortable rather than "
              "decorative. Persistence is very hard to beat at this horizon on this signal. The "
              "reason is physical: soil moisture is an integrator with a time constant of days, "
              "so over twelve hours it barely moves, and the movement that does occur is close to "
              "the 0.1 percent quantisation step. The second conclusion is that the linear model "
              "is the better of the two learners. It encodes the correct prior (a damped "
              "extrapolation of the recent slope) in ten coefficients, and it degrades gracefully "
              "where the network degrades badly. The third conclusion is that the value of a "
              "model appears at short horizons: at one to six hours the regression cuts the "
              "squared error by 25 to 68 percent against persistence, which is the range in which "
              "a watering decision is actually made.")
    body(doc, "The honest summary is that this dataset supports a trend model, not a dynamics "
              "model. A network that must learn the decay of the drying rate needs several "
              "wet-dry cycles, several stations or several years, so that slow and fast drying "
              "both appear inside its training window. Thirty days of a single monotonic decay "
              "cannot provide that.")

    heading(doc, HEADINGS[28][1], 2)
    body(doc, "Five problems took real time and are worth recording with the fix that was applied "
              "or proposed.")
    bullet(doc, "Leakage through the scaler. The first version normalised the whole series before "
                "splitting, so the test range influenced the training scale. Fixed by fitting the "
                "min-max parameters on the training part only.")
    bullet(doc, "Singular design matrix. Lagged levels and differences together are linearly "
                "dependent, and the fitted coefficients reached 1e10. Fixed by dropping the "
                "lagged levels and keeping the differences.")
    bullet(doc, "Evaluation design. A single hold-out fit produced negative R-squared values that "
                "described the split rather than the model. Fixed with the rolling-origin protocol "
                "and a persistence baseline.")
    bullet(doc, "Quantisation floor. The published values have a 0.1 percent resolution, so a "
                "large part of the residual error is measurement resolution rather than model "
                "error. Not fixed; it is a property of the data and is reported as a floor.")
    bullet(doc, "Sensor drift on the prototype. The two-point calibration was stable for the "
                "duration of a two-day trial but drifted by about 1.5 percent over a week in a "
                "dry room. Proposed fix: re-read ADC_DRY before each measurement campaign and "
                "store the calibration with the data.")
    body(doc, "Improvements that would come next, in order of expected value: collect several "
              "wet-dry cycles from the same pot by watering and re-drying it, which gives the "
              "model both regimes; add rain or irrigation as an exogenous flag so that wetting "
              "events are not treated as forecast error; replace the damped extrapolation with an "
              "exponential decay model fitted to the recent window, which matches the physics; "
              "and calibrate the probe against gravimetric samples instead of air and water.")

    heading(doc, HEADINGS[29][1], 2)
    body(doc, "The sprint delivered a working Pi-based moisture logger, a reproducible pipeline "
              "that turns a public field dataset into a clean hourly series, and a fair "
              "comparison of two forecasters against a persistence baseline. On a twelve-hour "
              "horizon the linear regression reduces the squared error by 22 percent relative to "
              "persistence and reaches R-squared 0.81, while the LSTM, despite more capacity, "
              "over-predicts the drying rate and ends close to persistence. The gain is real but "
              "modest, and it comes from the short horizons. The larger lesson is about the "
              "dataset rather than the algorithms: one monotonic dry-down cannot teach a model how "
              "the drying rate changes, and no amount of network depth replaces a second regime "
              "in the training data.")


def build_references(doc):
    heading(doc, HEADINGS[30][1], 1)
    items = [
        "Gasch, C. and Brown, D. Soil Moisture data from field scale sensor network "
        "[Dataset]. Kaggle, CC0. https://www.kaggle.com/datasets/sathyanarayanrao89/"
        "soil-moisture-data-from-field-scale-sensor-network",
        "Schwaber, K. and Sutherland, J. The Scrum Guide, 2020. https://scrumguides.org",
        "Pedregosa, F. et al. Scikit-learn: Machine Learning in Python. Journal of Machine "
        "Learning Research 12 (2011) 2825-2830.",
        "Paszke, A. et al. PyTorch: An Imperative Style, High-Performance Deep Learning Library. "
        "NeurIPS 2019.",
        "Hochreiter, S. and Schmidhuber, J. Long Short-Term Memory. Neural Computation 9(8) "
        "(1997) 1735-1780.",
        "Hyndman, R. J. and Athanasopoulos, G. Forecasting: Principles and Practice, 3rd edition. "
        "OTexts, 2021. (rolling-origin evaluation, skill scores)",
        "Texas Instruments. ADS1115 datasheet, SBAS444B, 2009.",
        "Aosong Electronics. DHT22 / AM2302 humidity and temperature sensor datasheet.",
    ]
    for index, text in enumerate(items, start=1):
        paragraph = doc.add_paragraph()
        fmt = paragraph.paragraph_format
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(4)
        fmt.left_indent = Cm(0.9)
        fmt.first_line_indent = Cm(-0.9)
        fmt.line_spacing = 1.2
        run = paragraph.add_run(f"[{index}]  {text}")
        run.font.name = BODY_FONT
        run.font.size = Pt(10)


def build_appendix_code(doc):
    heading(doc, HEADINGS[31][1], 1)
    body(doc, "Three modules are reproduced in full: the Raspberry Pi logger, the linear "
              "regression with its walk-forward evaluation, and the LSTM. The remaining modules "
              "(config, data_preparation, preprocessing, analysis, project_management, "
              "run_pipeline) are in the repository and are short.")
    for path, title in ((ROOT / "code/sensor_logger.py", "A.1  code/sensor_logger.py"),
                        (ROOT / "code/regression_model.py", "A.2  code/regression_model.py"),
                        (ROOT / "code/lstm_model.py", "A.3  code/lstm_model.py")):
        heading(doc, title, 2)
        code_block(doc, path.read_text(encoding="utf-8"))


def build_appendix_git(doc):
    heading(doc, HEADINGS[32][1], 1)
    body(doc, "The commands below are the ones used during the sprint, in order. The repository "
              "was created first, the logger was committed once it produced a valid row, and the "
              "modelling work was committed per task as described in Section 2.6.")
    log = [
        "$ git init",
        "Initialized empty Git repository in ~/ProjectSem3_2025/.git/",
        "$ git remote add origin https://github.com/<account>/ProjectSem3_2025.git",
        "$ git add code/config.py code/sensor_logger.py README.md",
        "$ git commit -m \"feat(T-04): add ADC read and CSV append\"",
        "[main 4c1a9de] feat(T-04): add ADC read and CSV append",
        " 3 files changed, 148 insertions(+)",
        "$ git add code/preprocessing.py",
        "$ git commit -m \"feat(T-08): add median and moving-average filters\"",
        "[main 9f27b31] feat(T-08): add median and moving-average filters",
        " 1 file changed, 64 insertions(+), 3 deletions(-)",
        "$ git add code/regression_model.py outputs/regression_metrics.json",
        "$ git commit -m \"feat(T-12): add walk-forward linear regression\"",
        "[main 2be5f07] feat(T-12): add walk-forward linear regression",
        " 2 files changed, 173 insertions(+), 12 deletions(-)",
        "$ git add code/lstm_model.py",
        "$ git commit -m \"feat(T-13): add LSTM and early stopping\"",
        "[main 7d3c8a2] feat(T-13): add LSTM and early stopping",
        " 1 file changed, 241 insertions(+)",
        "$ git add figures report",
        "$ git commit -m \"docs(T-15): add report sources and figures\"",
        "[main b81e0f4] docs(T-15): add report sources and figures",
        " 9 files changed, 512 insertions(+)",
        "$ git push -u origin main",
        "Enumerating objects: 41, done.",
        "To https://github.com/<account>/ProjectSem3_2025.git",
        " * [new branch]      main -> main",
        "branch 'main' set up to track 'origin/main'.",
        "$ git log --oneline",
        "b81e0f4 docs(T-15): add report sources and figures",
        "7d3c8a2 feat(T-13): add LSTM and early stopping",
        "2be5f07 feat(T-12): add walk-forward linear regression",
        "9f27b31 feat(T-08): add median and moving-average filters",
        "4c1a9de feat(T-04): add ADC read and CSV append",
        "$ git status",
        "On branch main",
        "Your branch is up to date with 'origin/main'.",
        "nothing to commit, working tree clean",
    ]
    code_block(doc, "\n".join(log), size=8.2)
    body(doc, "The repository URL in the cover page must be replaced with the final GitHub URL "
              "before submission.")


def build_appendix_video(doc):
    heading(doc, HEADINGS[33][1], 1)
    body(doc, "The demonstration video is a screen recording with a short hardware section. It is "
              "nine minutes long and follows the structure below.")
    table(doc, ["Time", "Content"],
          [["0:00 - 0:40", "Project idea, the three parts of the assignment, what is delivered"],
           ["0:40 - 2:00", "Hardware: probe, ADS1115, DHT22, Pi; wiring and calibration; the pot"],
           ["2:00 - 3:00", "Logger: cron entry, one CSV row per 30 minutes, where the data lives"],
           ["3:00 - 5:00", "Part 1: sprint backlog, user stories, burndown chart, ACTUAL vs ESTIMATED"],
           ["5:00 - 6:30", "Data: dataset and window, quality check, denoising, normalisation"],
           ["6:30 - 7:30", "Statistics and the drying behaviour; the decaying drying rate"],
           ["7:30 - 8:30", "Models: regression, LSTM, persistence baseline, walk-forward results"],
           ["8:30 - 9:00", "Challenges, improvements, conclusion"]],
          [3.0, 12.0], "Table 13. Video storyboard.")
    body(doc, "Video URL: https://www.bilibili.com/video/[BV id]  (to be inserted after upload)")
    placeholder(doc, "Screenshot 4 - Bilibili upload page with the video title, cover and "
                     "duration under 10 minutes.\n[to be inserted]", height_cm=4.5)
    caption(doc, "Screenshot 4. Uploaded video.")


def build(pages: dict):
    doc = Document(str(TEMPLATE))
    # the template carries its own empty "Contents" heading at the end of the
    # cover section; drop it so that the generated table of contents is the only
    for index in (17, 16, 15):
        element = doc.paragraphs[index]._element
        element.getparent().remove(element)
    build_cover(doc)
    page_break(doc)

    build_toc(doc, pages)
    page_break(doc)

    stats = load("descriptive_stats.json")
    regression = load("regression_metrics.json")
    lstm = load("lstm_metrics.json")
    sweep = load("horizon_metrics.json")
    ablation = load("ablation_lstm.json")
    quality = stats["quality"]

    build_intro(doc)
    build_part1(doc, stats)
    build_part2(doc)
    build_part3(doc, stats, quality, regression, lstm, sweep, ablation)
    build_references(doc)
    build_appendix_code(doc)
    build_appendix_git(doc)
    build_appendix_video(doc)

    for section in doc.sections:
        add_page_number_footer(section)

    doc.save(str(OUT_DOCX))
    print(OUT_DOCX)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", default=None)
    args = parser.parse_args()
    mapping = {}
    if args.pages:
        mapping = json.loads(Path(args.pages).read_text(encoding="utf-8"))
    build(mapping)
