# ⚙️ FCS Dynamic I/O Manager

A Streamlit web app that streamlines **I/O list management for Yokogawa FCS (Field Control Station)** systems. It replaces manual spreadsheet editing with a guided interface that validates hardware assignments, finds incomplete data, and exports a clean, updated I/O list.

## ✨ Features

### 1. Card provisioning with conflict checks
- Select an FCS, Node and Slot to add a new I/O card
- Automatically checks whether the slot is already occupied and **blocks duplicate assignments**
- Slot limits follow the hardware layout (6 slots on Node 1, 8 on other nodes)
- Option to create a new FCS or add an unlisted card model

### 2. Automatic card detection
- Scans the uploaded I/O list to learn each card model's **channel count**
- Suggests the most likely card for a node based on existing data
- Extracts the card number from the model name automatically

### 3. Full wiring details
Captures everything needed for each channel:
- Tag name and P&ID reference
- Marshaling cabinet, FTA and TB group
- Terminal block assignments (TB-1, TB-2, TB-3)

### 4. Missing data finder
- Finds every record with blank fields
- Filter step by step by **FCS → Node → Slot → Field**
- Fill gaps in bulk using dropdowns of values already in the dataset

### 5. Final inspection and export
- Interactive, editable table (AG Grid) with filtering and pagination
- Apply edits directly in the grid
- **Download the updated I/O list** as an Excel file

## 🛠️ Tech Stack
Python · Streamlit · Pandas · AG Grid (streamlit-aggrid) · OpenPyXL

## 📋 Input format
Upload an Excel file (`.xlsx`) containing at least these columns:

| Column | Description |
|---|---|
| `FCS` | Field Control Station name |
| `Node` | Node number |
| `Slot` | Slot number |
| `Card` | I/O card model |
| `Channel` | Channel number |

Optional columns used when present: `Name`, `P&ID`, `Comment`, `Marshaling Cabinet`, `FTA`, `TB Group`, `TB-1`, `TB-2`, `TB-3`, `Card No`.

## 🚀 Run it locally
```bash
git clone https://github.com/ianev96/fcs-io-manager.git
cd fcs-io-manager
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
streamlit run program.py
```
The app opens in your browser. Upload your I/O list Excel file to get started.

## 🧩 Workflow
1. **Upload** the FCS I/O list (.xlsx)
2. **Add cards** to empty node/slot positions with automatic validation
3. **Fill missing data** using the filtered missing-data finder
4. **Review and edit** everything in the final inspection grid
5. **Download** the updated Excel file

## 🔮 Future improvements
- Export reports of changes made per session
- Support for multiple sheets and project files
- Rule-based validation for tag naming conventions

---
Developed during my internship at Yokogawa · Built by [Evangelin](https://github.com/ianev96)
