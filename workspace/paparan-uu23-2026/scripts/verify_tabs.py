#!/usr/bin/env python3
import sys
from bs4 import BeautifulSoup

def verify():
    with open("storage/diff/pengantar-diskusi-uu-23.html", "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")
    
    for i in range(1, 7):
        article = soup.find("article", id=f"pg{i}")
        if not article:
            print(f"Halaman {i}: TIDAK DITEMUKAN!")
            continue
        tabs = article.find("div", class_="tabs").find_all("button", class_="tab")
        panes = article.find_all("section", class_="tabpane")
        
        first_tab = tabs[0]
        first_pane = panes[0]
        
        tab_key = first_tab.get("data-tab")
        tab_text = first_tab.text.strip()
        aria_sel = first_tab.get("aria-selected")
        
        pane_key = first_pane.get("data-pane")
        pane_hidden = first_pane.has_attr("hidden")
        
        print(f"Halaman {i}:")
        print(f"  - Tab #1: key={tab_key}, text='{tab_text}', aria-selected={aria_sel}")
        print(f"  - Pane #1: key={pane_key}, hidden={pane_hidden}")
        print(f"  - Total tabs: {len(tabs)}, Total panes: {len(panes)}")

if __name__ == "__main__":
    verify()
