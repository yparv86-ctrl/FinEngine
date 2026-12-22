"""Streamlit entry point for the free research pilot."""
import sys
sys.path.append("src")

import streamlit as st
from finenginepy.db import init_db, require_auth
from finenginepy.research_page import render_research


def pilot():
    init_db()
    require_auth()
    st.caption("Free beta · Use sample figures or enter your own.")
    render_research(allow_provider=False)


st.set_page_config(page_title="FinEngine | Free research beta", layout="wide")
st.navigation([st.Page(pilot, title="Research scenarios", default=True)]).run()
