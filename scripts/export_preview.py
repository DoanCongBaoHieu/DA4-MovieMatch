"""Xuất trang HTML để có thể mở ngay từ File Explorer."""
from app.catalog import ROOT
from app.services.home import render_home

if __name__ == "__main__":
    path = ROOT.parent / "XEM_THU.html"
    path.write_text(render_home("app/static"), encoding="utf-8")
    print(path.name)
