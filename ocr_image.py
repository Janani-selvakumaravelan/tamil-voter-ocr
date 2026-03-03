import os
import glob
import pytesseract
import pandas as pd
import re
from pdf2image import convert_from_path
import gc

# ================= CONFIGURATION =================
INPUT_FOLDER = "Input_PDFs"
OUTPUT_FOLDER = "Output_CSVs"

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

os.makedirs(OUTPUT_FOLDER, exist_ok=True)
# =================================================


# ================= CLEAN EPIC =================
def clean_epic(text):
    text = text.strip().upper()
    text = re.sub(r'[^A-Z0-9]', '', text)

    if len(text) >= 10:
        alpha = text[:3]
        num = text[3:].replace('O', '0').replace('S', '5').replace('I', '1')
        return alpha + num

    return text


# ================= PARSE TAMIL TEXT =================
def parse_tamil_text(text):

    data = {
        "Name": "",
        "Relation": "",
        "Relation Name": "",
        "House No": "",
        "Age": "",
        "Gender": ""
    }

    text = text.replace('\n', ' ')
    text = re.sub(r'\s+', ' ', text)

    # Name
    name_match = re.search(r'பெயர்\s*[:\-]?\s*([^\:]+?)(?=\s*(?:தந்தை|கணவர்|தாயின்|வீட்டு|வயது|\d))', text)
    if name_match:
        data["Name"] = name_match.group(1).strip()

    # Relation Type
    if "கணவர்" in text:
        data["Relation"] = "கணவர்"
    elif "தாயின்" in text:
        data["Relation"] = "தாய்"
    else:
        data["Relation"] = "தந்தை"

    # Relation Name
    rel_match = re.search(r'(?:தந்தையின்|கணவர்|தாயின்).*?பெயர்\s*[:\-]?\s*([^\:]+?)(?=\s*(?:வீட்டு|வயது|\d))', text)
    if rel_match:
        data["Relation Name"] = rel_match.group(1).strip()

    # House Number
    house_match = re.search(r'வீட்டு\s*எண்\s*[:\-]?\s*([0-9A-Za-z/\-]+)', text)
    if house_match:
        data["House No"] = house_match.group(1)

    # Age + Gender Combined Pattern (IMPORTANT FIX)
    age_gender_match = re.search(r'(\d{1,3})\s*[:\-]?\s*(ஆண்|பெண்)', text)
    if age_gender_match:
        data["Age"] = age_gender_match.group(1)
        data["Gender"] = age_gender_match.group(2)
    else:
        age_match = re.search(r'வயது\s*[:\-]?\s*(\d+)', text)
        gender_match = re.search(r'பாலினம்\s*[:\-]?\s*(ஆண்|பெண்)', text)

        if age_match:
            data["Age"] = age_match.group(1)
        if gender_match:
            data["Gender"] = gender_match.group(1)

    return data


# ================= PROCESS PDF =================
def process_single_pdf(pdf_path):

    try:
        pages = convert_from_path(pdf_path, dpi=300)
    except Exception as e:
        print(f"  [ERROR] Could not read {pdf_path}: {e}")
        return None

    pdf_data = []
    print(f"  > Processing {len(pages)} pages...")

    full_text = ""

    for page_img in pages:
        text = pytesseract.image_to_string(
            page_img,
            lang='tam+eng',
            config='--psm 6'
        )
        full_text += "\n" + text

    # Split by EPIC pattern
    blocks = re.split(r'([A-Z]{3}[0-9]{7})', full_text)

    for i in range(1, len(blocks), 2):

        epic = clean_epic(blocks[i])
        content = blocks[i + 1]

        details = parse_tamil_text(content)

        row = {
            "வ.எண் (S.No)": "",
            "அடையாள அட்டை எண் (EPIC No)": epic,
            "பெயர் (Name)": details["Name"],
            "உறவு (Relation)": details["Relation"],
            "உறவினர் பெயர் (Relation Name)": details["Relation Name"],
            "வீட்டு எண் (House No)": details["House No"],
            "வயது (Age)": details["Age"],
            "பாலினம் (Gender)": details["Gender"],
            "Source_File": os.path.basename(pdf_path)
        }

        pdf_data.append(row)

    del pages
    gc.collect()

    return pd.DataFrame(pdf_data)


# ================= MAIN =================
def main():

    pdf_files = glob.glob(os.path.join(INPUT_FOLDER, "*.pdf"))
    total = len(pdf_files)

    print(f"=== Found {total} PDFs in '{INPUT_FOLDER}' ===")

    for i, pdf_file in enumerate(pdf_files):

        filename = os.path.basename(pdf_file)
        print(f"\n[{i+1}/{total}] Processing: {filename}...")

        df = process_single_pdf(pdf_file)

        if df is not None and not df.empty:

            cols = [
                "வ.எண் (S.No)",
                "அடையாள அட்டை எண் (EPIC No)",
                "பெயர் (Name)",
                "உறவு (Relation)",
                "உறவினர் பெயர் (Relation Name)",
                "வீட்டு எண் (House No)",
                "வயது (Age)",
                "பாலினம் (Gender)",
                "Source_File"
            ]

            df = df.reindex(columns=cols)

            out_path = os.path.join(OUTPUT_FOLDER, filename.replace(".pdf", ".csv"))

            df.to_csv(out_path, index=False, encoding='utf-8-sig')

            print(f"  [SUCCESS] Saved CSV to: {out_path}")

        else:
            print(f"  [WARNING] No data found in {filename}")

    print("\n" + "=" * 40)
    print("BATCH PROCESSING COMPLETE")
    print("=" * 40)


if __name__ == "__main__":
    main()