import os
import re
import io
import pandas as pd
import streamlit as st
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, DataReturnMode

def extract_card_number(card_name: str) -> str:
    """Extracts numeric identifier from card model names."""
    if not card_name or pd.isna(card_name):
        return ""
    match = re.search(r'\d+', str(card_name))
    return match.group(0) if match else ""

def build_dynamic_card_channel_map(df: pd.DataFrame) -> dict:
    """Scans the uploaded DataFrame to extract card models and max channels."""
    card_map = {}
    if "Card" in df.columns and "Channel" in df.columns:
        temp_df = df.dropna(subset=["Card", "Channel"]).copy()
        temp_df["Card_Clean"] = temp_df["Card"].astype(str).str.strip().str.upper()
        temp_df["Channel_Num"] = pd.to_numeric(temp_df["Channel"], errors="coerce")
        
        grouped = temp_df.groupby("Card_Clean")["Channel_Num"].max()
        for card_name, max_ch in grouped.items():
            if pd.notna(max_ch) and max_ch > 0:
                card_map[card_name] = int(max_ch)
    return card_map

def resolve_channel_count(card_name: str, dynamic_map: dict) -> int:
    card_key = str(card_name).strip().upper()
    return dynamic_map.get(card_key, 16)

st.set_page_config(page_title="FCS Dynamic I/O Manager", layout="wide")

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .hero-container {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        color: #FFFFFF;
        margin-bottom: 1.5rem;
    }
    .hero-title {
        font-size: 2.2rem !important;
        font-weight: 800 !important;
        color: #F8FAFC !important;
        margin: 0 !important;
    }
    .green-alert-box {
        background-color: #F0FDF4;
        border: 2px solid #22C55E;
        color: #15803D;
        padding: 1.2rem;
        border-radius: 10px;
        font-weight: 600;
        margin-bottom: 1.5rem;
    }
    .status-badge-occupied {
        background-color: #FEF2F2;
        border: 2px solid #EF4444;
        color: #B91C1C;
        padding: 1.2rem;
        border-radius: 10px;
        font-weight: 600;
        margin-bottom: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero-container">
    <div class="hero-title">FCS Dynamic I/O Manager</div>
</div>
""", unsafe_allow_html=True)

uploaded_file = st.file_uploader("Upload FCS Excel File (.xlsx)", type=["xlsx", "xls"])

if uploaded_file is not None:
    if "uploaded_filename" not in st.session_state or st.session_state.uploaded_filename != uploaded_file.name:
        st.session_state.master_df = pd.read_excel(uploaded_file)
        st.session_state.uploaded_filename = uploaded_file.name
else:
    st.info("👆 Please upload an Excel file")
    st.stop()

df = st.session_state.master_df

required_cols = ["Node", "Slot", "Card", "Channel", "FCS"]
missing_cols = [col for col in required_cols if col not in df.columns]
if missing_cols:
    st.error(f"Missing required column(s): `{', '.join(missing_cols)}` in active dataset.")
    st.stop()

df["_Node_Num"] = pd.to_numeric(df["Node"], errors="coerce")
df["_Slot_Num"] = pd.to_numeric(df["Slot"], errors="coerce")

card_channel_map = build_dynamic_card_channel_map(df)
existing_cards = sorted(list(card_channel_map.keys()))
existing_cards.append("+ Add Unlisted Card Model")

existing_fcs = sorted(df["FCS"].dropna().astype(str).str.strip().unique().tolist())

def get_unique_options(column_name: str) -> list:
    if column_name in df.columns:
        return sorted(df[column_name].dropna().astype(str).str.strip().unique().tolist())
    return []

marshaling_opts = get_unique_options("Marshaling Cabinet")
fta_opts = get_unique_options("FTA")
tb_group_opts = get_unique_options("TB Group")

st.divider()

tab_add_card, tab_unfilled, tab_master = st.tabs([
    "1. Add Card to Empty Node/Slot", 
    "2. Missing Data", 
    "3. Final Inspection"
])

with tab_add_card:
    st.subheader("Add Card Provisioning")

    if "card_added_counter" not in st.session_state:
        st.session_state.card_added_counter = 0

    c_fcs_sel, c_node_sel, c_slot_sel = st.columns(3)
    
    with c_fcs_sel:
        fcs_choice = st.selectbox("Select FCS Target", options=existing_fcs + ["+ Create New FCS"], key="sel_fcs")
        is_new_fcs = (fcs_choice == "+ Create New FCS")
        if is_new_fcs:
            target_fcs_name = st.text_input("New FCS Name", value="FCS0105", key="new_fcs_name_inp").strip()
        else:
            target_fcs_name = str(fcs_choice).strip()

    with c_node_sel:
        node_val = st.selectbox("Select Target Node", options=list(range(1, 15)), index=0, key="sel_node")
        
    with c_slot_sel:
        slot_options = list(range(1, 7)) if node_val == 1 else list(range(1, 9))
        slot_val = st.selectbox("Select Target Slot", options=slot_options, index=0, key="sel_slot")

    fcs_mask = df["FCS"].astype(str).str.strip().str.upper() == target_fcs_name.upper()
    node_mask = df["_Node_Num"] == int(node_val)
    slot_mask = df["_Slot_Num"] == int(slot_val)

    slot_occupancy = df[fcs_mask & node_mask & slot_mask]
    is_slot_occupied = not slot_occupancy.empty

    st.markdown(f"#### 📊 Existing Field Data for `{target_fcs_name}` | Node `{node_val}` | Slot `{slot_val}`")
    
    if not slot_occupancy.empty:
        display_preview = slot_occupancy.drop(columns=["_Node_Num", "_Slot_Num"], errors="ignore")
        st.dataframe(display_preview, use_container_width=True, hide_index=True)
    else:
        st.info(f"ℹ️ No existing channels/data found for FCS: **{target_fcs_name}**, Node: **{node_val}**, Slot: **{slot_val}**.")

    st.markdown("---")

    auto_recognized_card = None
    if is_slot_occupied:
        auto_recognized_card = str(slot_occupancy["Card"].dropna().iloc[0]).strip().upper() if not slot_occupancy["Card"].dropna().empty else None
    else:
        node_matches = df[fcs_mask & (df["_Node_Num"] == int(node_val)) & (df["Card"].notna())]
        if not node_matches.empty:
            auto_recognized_card = str(node_matches["Card"].mode().iloc[0]).strip().upper()

    card_index = 0
    if auto_recognized_card and auto_recognized_card in existing_cards:
        card_index = existing_cards.index(auto_recognized_card)

    if is_slot_occupied:
        st.markdown(f'''
            <div class="status-badge-occupied">
                🚫 ACTION BLOCKED: FCS "{target_fcs_name}" | Node {node_val}, Slot {slot_val} is already occupied by card <code>{auto_recognized_card}</code>.
            </div>
        ''', unsafe_allow_html=True)
    else:
        st.markdown(f'''
            <div class="green-alert-box">
                ✅ ALLOWED: Node {node_val}, Slot {slot_val} under "{target_fcs_name}" is empty and authorized for card provisioning.
            </div>
        ''', unsafe_allow_html=True)

        c_card, c_num, c_channels = st.columns(3)
        with c_card:
            card_val = st.selectbox("Select Card Model", options=existing_cards, index=card_index)
            if card_val == "+ Add Unlisted Card Model":
                card_val = st.text_input("Enter New Card Name", value="CUSTOM_CARD").strip().upper()

        with c_num:
            auto_detected_num = extract_card_number(card_val)
            card_num_val = st.text_input("Auto Card Number", value=auto_detected_num)

        detected_channels = resolve_channel_count(card_val, card_channel_map)

        with c_channels:
            num_channels = st.number_input(
                "Detected Channels (Autolocked)", 
                value=detected_channels,
                disabled=True
            )

        st.markdown("#### Marshaling & Terminal Block Configuration")
        m_col1, m_col2, m_col3 = st.columns(3)
        
        with m_col1:
            marshaling_choice = st.selectbox("Marshaling Cabinet", options=marshaling_opts + ["+ Add New"] if marshaling_opts else ["+ Add New"])
            marshaling_val = st.text_input("Custom Marshaling Cabinet", value="MC-01") if marshaling_choice == "+ Add New" else marshaling_choice

        with m_col2:
            fta_choice = st.selectbox("FTA Target", options=fta_opts + ["+ Add New"] if fta_opts else ["+ Add New"])
            fta_val = st.text_input("Custom FTA", value="FTA-01") if fta_choice == "+ Add New" else fta_choice

        with m_col3:
            tb_grp_choice = st.selectbox("TB Group", options=tb_group_opts + ["+ Add New"] if tb_group_opts else ["+ Add New"])
            tb_grp_val = st.text_input("Custom TB Group", value="TBG-01") if tb_grp_choice == "+ Add New" else tb_grp_choice

        tb_col1, tb_col2, tb_col3 = st.columns(3)
        with tb_col1:
            tb1_val = st.text_input("TB-1 Base Assignment", value="TB1-01")
        with tb_col2:
            tb2_val = st.text_input("TB-2 Base Assignment", value="TB2-01")
        with tb_col3:
            tb3_val = st.text_input("TB-3 Base Assignment", value="TB3-01")

        with st.form("add_new_card_form"):
            st.markdown("#### Initial Tag Inputs")
            new_inputs = []
            cnt = st.session_state.card_added_counter
            
            for ch in range(1, int(detected_channels) + 1):
                ca, cb, cc = st.columns([1, 2, 2])
                with ca:
                    st.markdown(f"**Ch {ch:02d}**")
                with cb:
                    tag_n = st.text_input("Tag Name", key=f"ac_tag_{cnt}_{ch}", label_visibility="collapsed", placeholder="Tag Name")
                with cc:
                    pid_n = st.text_input("P&ID", key=f"ac_pid_{cnt}_{ch}", label_visibility="collapsed", placeholder="P&ID No")

                card_entry = {
                    "FCS": target_fcs_name,
                    "Node": node_val,
                    "Slot": slot_val,
                    "Card": card_val,
                    "Channel": ch,
                    "Name": tag_n,
                    "P&ID": pid_n,
                    "Comment": "",
                    "Marshaling Cabinet": marshaling_val,
                    "FTA": fta_val,
                    "TB Group": tb_grp_val,
                    "TB-1": tb1_val,
                    "TB-2": tb2_val,
                    "TB-3": tb3_val,
                    "Train": 1,
                    "Unit": 0
                }
                
                if "Card No" in df.columns or "CardNumber" in df.columns or "Card_No" in df.columns:
                    col_key = [c for c in ["Card No", "CardNumber", "Card_No"] if c in df.columns][0]
                    card_entry[col_key] = card_num_val

                new_inputs.append(card_entry)

            if st.form_submit_button("➕ Append Card Data", type="primary"):
                new_card_df = pd.DataFrame(new_inputs)
                master_clean = st.session_state.master_df.drop(columns=["_Node_Num", "_Slot_Num"], errors="ignore")
                st.session_state.master_df = pd.concat([master_clean, new_card_df], ignore_index=True)
                st.session_state.card_added_counter += 1
                st.toast("✅ Card appended dynamically!")
                st.rerun()


with tab_unfilled:
    st.subheader("Missing Data")

    def is_missing(val):
        return pd.isna(val) or str(val).strip() == ""

    all_data_cols = [c for c in df.columns if not c.startswith("_")]

    global_missing_mask = df[all_data_cols].applymap(is_missing).any(axis=1)
    missing_records_df = df[global_missing_mask].copy()

    if missing_records_df.empty:
        st.success("🎉 All records are completely filled!")
    else:
        st.markdown("#### Filter Channels with Missing Data")
        
        col_fcs, col_node, col_slot, col_field = st.columns(4)

        unfilled_fcs_opts = sorted(missing_records_df["FCS"].dropna().astype(str).str.strip().unique().tolist())
        with col_fcs:
            sel_fcs = st.selectbox("Select FCS Target", options=["-- Select FCS --"] + unfilled_fcs_opts, key="autofill_fcs")

        unfilled_node_opts = []
        if sel_fcs != "-- Select FCS --":
            fcs_filtered = missing_records_df[missing_records_df["FCS"].astype(str).str.strip() == sel_fcs]
            unfilled_node_opts = sorted(fcs_filtered["_Node_Num"].dropna().astype(int).unique().tolist())
        
        with col_node:
            sel_node = st.selectbox("Select Node", options=["-- Select Node --"] + unfilled_node_opts, key="autofill_node")

        unfilled_slot_opts = []
        if sel_fcs != "-- Select FCS --" and sel_node != "-- Select Node --":
            node_filtered = fcs_filtered[fcs_filtered["_Node_Num"] == int(sel_node)]
            unfilled_slot_opts = sorted(node_filtered["_Slot_Num"].dropna().astype(int).unique().tolist())

        with col_slot:
            sel_slot = st.selectbox("Select Slot", options=["-- Select Slot --"] + unfilled_slot_opts, key="autofill_slot")

        cols_with_missing = []
        if sel_fcs != "-- Select FCS --" and sel_node != "-- Select Node --" and sel_slot != "-- Select Slot --":
            slot_filtered = node_filtered[node_filtered["_Slot_Num"] == int(sel_slot)]
            cols_with_missing = [c for c in all_data_cols if slot_filtered[c].apply(is_missing).any()]

        with col_field:
            sel_field = st.selectbox("Select Field to Populate", options=["-- Select Field --"] + cols_with_missing, key="autofill_field")

        if sel_fcs != "-- Select FCS --" and sel_node != "-- Select Node --" and sel_slot != "-- Select Slot --" and sel_field != "-- Select Field --":
            target_rows = slot_filtered[slot_filtered[sel_field].apply(is_missing)]

            st.markdown(f'''
                <div class="green-alert-box">
                    Found <strong>{len(target_rows)}</strong> channel(s) requiring entry for <code>{sel_field}</code>.
                </div>
            ''', unsafe_allow_html=True)

            existing_field_options = get_unique_options(sel_field)

            with st.form("targeted_autofill_form"):
                updates = {}
                for idx, row in target_rows.iterrows():
                    ch_val = row.get("Channel", "N/A")
                    card_val = row.get("Card", "N/A")
                    
                    st.markdown(f"**Ch {ch_val}** (`{card_val}`):")
                    
                    if existing_field_options:
                        chosen_opt = st.selectbox(
                            f"Select {sel_field} value", 
                            options=["-- Select Value --"] + existing_field_options, 
                            key=f"tf_opt_{idx}_{sel_field}"
                        )
                        updates[idx] = "" if chosen_opt == "-- Select Value --" else chosen_opt
                    else:
                        new_val = st.text_input(f"Enter {sel_field}", key=f"tf_{idx}_{sel_field}", placeholder=f"Specify {sel_field} value...")
                        updates[idx] = new_val

                if st.form_submit_button(f"💾 Save & Commit {sel_field} to Database", type="primary"):
                    for idx, val in updates.items():
                        if str(val).strip() != "":
                            st.session_state.master_df.at[idx, sel_field] = val
                    st.toast(f"✅ Committed updates for {sel_field}!")
                    st.rerun()


with tab_master:
    st.subheader("Final Inspection")
    filtered_df = st.session_state.master_df.drop(columns=["_Node_Num", "_Slot_Num"], errors="ignore").copy()

    for col in filtered_df.columns:
        filtered_df[col] = filtered_df[col].fillna("").astype(str)

    # Configure AG Grid
    gb = GridOptionsBuilder.from_dataframe(filtered_df)
    gb.configure_default_column(
        editable=True,
        sortable=False,
        resizable=True,
        filterable=True,
        filter="agSetColumnFilter",
        floatingFilter=False
    )
    gb.configure_pagination(paginationAutoPageSize=False, paginationPageSize=20)
    grid_options = gb.build()

    for col in grid_options['columnDefs']:
        col['sortable'] = False
        col['menuTabs'] = ['generalMenuTab', 'filterMenuTab']
        col['mainMenuItems'] = ['sortAscending', 'sortDescending', 'separator', 'resetColumns']

    grid_response = AgGrid(
        filtered_df,
        gridOptions=grid_options,
        update_mode=GridUpdateMode.MODEL_CHANGED,
        data_return_mode=DataReturnMode.FILTERED_AND_SORTED,
        fit_columns_on_grid_load=False,
        theme="streamlit",
        height=500,
        enable_enterprise_modules=True,
        reload_data=False
    )

    updated_data = pd.DataFrame(grid_response['data'])

    if st.button("💾 Apply Grid Edits"):
        st.session_state.master_df = updated_data
        st.toast("✅ Table updates applied!")
        st.rerun()

    st.divider()


    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        st.session_state.master_df.drop(columns=["_Node_Num", "_Slot_Num"], errors="ignore").to_excel(writer, index=False)
    
    st.download_button(
        label="📥 Download Updated Excel File",
        data=output.getvalue(),
        file_name=st.session_state.get("uploaded_filename", "FCS_Data.xlsx"),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary"
    )