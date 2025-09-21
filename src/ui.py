import streamlit as st
from streamlit_ace import st_ace
import subprocess
import difflib
import os
from submit_button import submit_execution_goal  # Add this import at the top
from agent_connection import poll_and_remediate  # Add this import at the top

# --- Helper functions ---

def read_file_from_execution_goals(filename):
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    file_path = os.path.join(root_dir, "execution-goals", filename)
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"❌ Error reading {filename}: {e}"

def run_script_live(script, args):
    """Run a script and yield stdout lines live."""
    process = subprocess.Popen(
        ["python", script] + args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    for line in process.stdout:
        yield line
    process.stdout.close()
    process.wait()

def apply_diff(original_text, diff_text):
    """Apply a unified diff to the original text and return the result."""
    original_lines = original_text.splitlines(keepends=True)
    diff_lines = diff_text.splitlines(keepends=True)
    try:
        patched = list(difflib.restore(diff_lines, 2))
        return "".join(patched)
    except Exception:
        # If diff can't be applied, just return original
        return original_text

# --- Streamlit UI ---

st.set_page_config(page_title="Execution Goal Pipeline", layout="wide")

# Session state for code editors and diff
if "execution_goal" not in st.session_state:
    st.session_state.execution_goal = ""
if "remediation_diff" not in st.session_state:
    st.session_state.remediation_diff = ""
if "remediated_goal" not in st.session_state:
    st.session_state.remediated_goal = ""
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "Submit"
if "console_submit" not in st.session_state:
    st.session_state.console_submit = ""
if "console_poll" not in st.session_state:
    st.session_state.console_poll = ""

tabs = st.tabs(["Submit", "Poll & Remediation"])

# --- Submit Tab ---
with tabs[0]:
    st.session_state.active_tab = "Submit"
    st.header("Submit Execution Goal")
    st.markdown("Paste your execution goal JSON below:")

    # Code editor for execution goal
    execution_goal = st_ace(
        value=st.session_state.execution_goal,
        language="json",
        theme="monokai",
        key="submit_editor",
        height=300
    )
    st.session_state.execution_goal = execution_goal

    # Environment dropdown
    environment = st.selectbox("Environment", ["Dev", "Ppe", "Prod"], key="env_select")

    # Submit button
    submit_col1, submit_col2 = st.columns([1, 3])
    with submit_col1:
        if st.button("Submit Execution Goal", key="submit_btn"):
            st.session_state.console_submit = ""
            with st.spinner("Submitting..."):
                # Call the function directly and capture its output
                result = submit_execution_goal(st.session_state.execution_goal, environment)
                st.session_state.console_submit += result + "\n"
            st.success("Execution goal submitted!")

    # Live console output
    st.text_area("Console Output", value=st.session_state.console_submit, height=150, key="console_submit_area")

# --- Poll & Remediation Tab ---
with tabs[1]:
    st.session_state.active_tab = "Poll"
    st.header("Poll for Remediation")
    st.markdown("Review and apply code suggestions from the agent.")

    # Code editor for execution goal (copied from submit tab)
    poll_editor = st_ace(
        value=st.session_state.remediated_goal or st.session_state.execution_goal,
        language="json",
        theme="monokai",
        key="poll_editor",
        height=300
    )

    # Poll button
    poll_col1, poll_col2, poll_col3 = st.columns([1, 1, 3])
    with poll_col1:
        poll_clicked = st.button("Poll for Execution Goal", key="poll_btn")
    with poll_col2:
        tick = st.button("✅ Apply Diff", key="tick_btn")
        cross = st.button("❌ Reject Diff", key="cross_btn")

    # Live console output for polling
    st.text_area("Console Output", value=st.session_state.console_poll, height=150, key="console_poll_area")

    # Handle polling
    if poll_clicked:
        st.session_state.console_poll = ""
        with st.spinner("Polling..."):
            # Call the actual poll_and_remediate function
            has_fix, fix_or_message = poll_and_remediate(st.session_state.execution_goal)
            if has_fix:
                st.session_state.remediated_goal = fix_or_message
                st.session_state.console_poll += "Agent returned a code suggestion diff.\n"
            else:
                st.session_state.console_poll += fix_or_message + "\n"
        if has_fix:
            st.info("Diff suggestion received. Review below.")
        else:
            st.warning("No fix suggested. See console output.")

    # Show diff if available
    if st.session_state.remediated_goal:
        st.subheader("Code Suggestion (Diff)")
        st.code(st.session_state.remediated_goal, language="diff")

        # Apply or reject diff
        if tick:
            # Read updated_execution_goal.json and update editors
            updated_content = read_file_from_execution_goals("updated_execution_goal.json")
            st.session_state.remediated_goal = updated_content
            st.session_state.execution_goal = updated_content  # Copy to submit tab
            st.success("Diff applied! Navigating to Submit tab...")
            st.experimental_set_query_params(tab="Submit")
            st.experimental_rerun()
        elif cross:
            # Read original_execution_goal.json and update editors
            original_content = read_file_from_execution_goals("original_execution_goal.json")
            st.session_state.remediated_goal = original_content
            st.session_state.execution_goal = original_content  # Copy to submit tab
            st.info("Diff rejected. Navigating to Submit tab...")
            st.experimental_set_query_params(tab="Submit")
            st.experimental_rerun()

# Detect tab switch and sync editors
if st.session_state.active_tab == "Submit" and st.session_state.get("last_tab") == "Poll":
    # If user switched from Poll to Submit, do nothing
    pass
elif st.session_state.active_tab == "Poll" and st.session_state.get("last_tab") != "Poll":
    # If user switched to Poll tab, copy submit editor content unless a remediation is present
    if not st.session_state.remediated_goal:
        st.session_state.remediated_goal = st.session_state.execution_goal

# Track last tab for next run
st.session_state.last_tab = st.session_state.active_tab