import sys
sys.path.append("src")

import streamlit as st
from finenginepy.db import init_db, require_auth
from finenginepy.research_page import render_research

st.set_page_config(page_title="FinEngine | Research scenarios", layout="wide")
init_db()
require_auth()
render_research(allow_provider=True)
