#!/usr/bin/env python3
"""Best-effort downloader for the vetted FREE/LEGAL OS / kernel / compiler texts.

Downloads each source, converts to .txt under Books/<subject>/, and writes a
fetch report. NEVER raises -- a dead link or missing converter just means that
one book is skipped (only Wave-2 group 14 depends on these). PDFs use pypdf if
available; HTML is tag-stripped with the stdlib parser; .txt/.md stored as-is.
"""
import os, sys, time, urllib.request, html.parser

ROOT = r"C:\Users\Oleh\Documents\GitHub\Neural_Networks_Articles"
BOOKS = os.path.join(ROOT, "Books")
UA = "Mozilla/5.0 (research; books-fetch) Python-urllib"

# (subject, out_name, url, kind)  kind in {pdf, html, txt}
SOURCES = [
    # --- Operating systems (OSTEP key chapters + xv6 + semaphores) ---
    ("operating_systems", "ostep_vm_paging",        "https://pages.cs.wisc.edu/~remzi/OSTEP/vm-paging.pdf", "pdf"),
    ("operating_systems", "ostep_cpu_sched",        "https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-sched.pdf", "pdf"),
    ("operating_systems", "ostep_vm_beyondphys",    "https://pages.cs.wisc.edu/~remzi/OSTEP/vm-beyondphys.pdf", "pdf"),
    ("operating_systems", "ostep_threads_sema",     "https://pages.cs.wisc.edu/~remzi/OSTEP/threads-sema.pdf", "pdf"),
    ("operating_systems", "ostep_cpu_mechanisms",   "https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-mechanisms.pdf", "pdf"),
    ("operating_systems", "ostep_vm_tlbs",          "https://pages.cs.wisc.edu/~remzi/OSTEP/vm-tlbs.pdf", "pdf"),
    ("operating_systems", "xv6_book",               "https://pdos.csail.mit.edu/6.828/2023/xv6/book-riscv-rev3.pdf", "pdf"),
    ("operating_systems", "little_book_of_semaphores", "https://greenteapress.com/semaphores/LittleBookOfSemaphores.pdf", "pdf"),
    # --- Linux kernel (LDD3 chapters + LKMPG + eBPF) ---
    ("linux_kernel", "ldd3_ch01_intro",   "https://lwn.net/images/pdf/LDD3/ch01.pdf", "pdf"),
    ("linux_kernel", "ldd3_ch02_modules", "https://lwn.net/images/pdf/LDD3/ch02.pdf", "pdf"),
    ("linux_kernel", "ldd3_ch03_char",    "https://lwn.net/images/pdf/LDD3/ch03.pdf", "pdf"),
    ("linux_kernel", "ldd3_ch15_memmap",  "https://lwn.net/images/pdf/LDD3/ch15.pdf", "pdf"),
    ("linux_kernel", "lkmpg",             "https://sysprog21.github.io/lkmpg/", "html"),
    ("linux_kernel", "ebpf_what_is",      "https://ebpf.io/what-is-ebpf/", "html"),
    # --- Compilers (Crenshaw txt + Wirth + Ghuloum + Crafting Interpreters) ---
    ("compilers", "crenshaw_01_intro",    "https://compilers.iecc.com/crenshaw/tutor1.txt", "txt"),
    ("compilers", "crenshaw_02_expr",     "https://compilers.iecc.com/crenshaw/tutor2.txt", "txt"),
    ("compilers", "crenshaw_05_control",  "https://compilers.iecc.com/crenshaw/tutor5.txt", "txt"),
    ("compilers", "wirth_compiler_construction_1", "https://people.inf.ethz.ch/wirth/CompilerConstruction/CompilerConstruction1.pdf", "pdf"),
    ("compilers", "wirth_compiler_construction_2", "https://people.inf.ethz.ch/wirth/CompilerConstruction/CompilerConstruction2.pdf", "pdf"),
    ("compilers", "ghuloum_incremental",  "http://scheme2006.cs.uchicago.edu/11-ghuloum.pdf", "pdf"),
    ("compilers", "crafting_interpreters_map", "https://craftinginterpreters.com/a-map-of-the-territory.html", "html"),
    ("compilers", "crafting_interpreters_treewalk", "https://craftinginterpreters.com/a-tree-walk-interpreter.html", "html"),
]


class _Stripper(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.buf = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "header", "footer"):
            self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "header", "footer") and self.skip:
            self.skip -= 1
    def handle_data(self, data):
        if not self.skip:
            t = data.strip()
            if t:
                self.buf.append(t)
    def text(self):
        return "\n".join(self.buf)


def download(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def pdf_to_text(raw_bytes, tmp_path):
    with open(tmp_path, "wb") as fh:
        fh.write(raw_bytes)
    # try pypdf
    try:
        from pypdf import PdfReader
        rd = PdfReader(tmp_path)
        return "\n".join((p.extract_text() or "") for p in rd.pages)
    except Exception:
        pass
    try:
        import PyPDF2
        rd = PyPDF2.PdfReader(tmp_path)
        return "\n".join((p.extract_text() or "") for p in rd.pages)
    except Exception:
        return None  # leave the raw .pdf, note conversion pending


def main():
    report = []
    ok = pend = fail = 0
    for subject, name, url, kind in SOURCES:
        d = os.path.join(BOOKS, subject)
        os.makedirs(d, exist_ok=True)
        out_txt = os.path.join(d, name + ".txt")
        if os.path.exists(out_txt) and os.path.getsize(out_txt) > 500:
            report.append("SKIP (exists)  %s/%s.txt" % (subject, name)); ok += 1; continue
        try:
            raw = download(url)
        except Exception as e:
            report.append("FAIL dl   %-40s %s :: %r" % (subject + "/" + name, url, e)); fail += 1; continue
        try:
            if kind == "pdf":
                text = pdf_to_text(raw, os.path.join(d, name + ".pdf"))
                if not text or len(text.strip()) < 200:
                    report.append("PEND conv %-40s (saved .pdf; pypdf missing/failed) %s" % (subject + "/" + name, url)); pend += 1; continue
            elif kind == "html":
                s = _Stripper(); s.feed(raw.decode("utf-8", "replace")); text = s.text()
            else:  # txt / md
                text = raw.decode("utf-8", "replace")
            header = "SOURCE_URL: %s\nLICENSE: free/legal edition (see research/_sources/book-acquisition.md)\n\n" % url
            with open(out_txt, "w", encoding="utf-8") as fh:
                fh.write(header + text)
            report.append("OK   %-40s %7d chars  %s" % (subject + "/" + name, len(text), url)); ok += 1
        except Exception as e:
            report.append("FAIL conv %-40s %r" % (subject + "/" + name, e)); fail += 1
        time.sleep(0.3)

    rep = "BOOK FETCH REPORT  (ok=%d pending_conversion=%d fail=%d)\n\n" % (ok, pend, fail) + "\n".join(report) + "\n"
    with open(os.path.join(BOOKS, "_fetch_report.txt"), "w", encoding="utf-8") as fh:
        fh.write(rep)
    print(rep)

if __name__ == "__main__":
    main()
