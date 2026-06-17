# Book Acquisition — Free/Legal Systems-Software Texts

This corpus mines operating-systems, Linux-kernel, and compiler texts for transferable patterns
(group `14_systems_software_lessons/`). To respect copyright, **only freely and legally available
editions were acquired** — author-hosted PDFs, Creative-Commons books, and free online editions.
All 22 sources were downloaded and converted to `.txt` under `Books/<subject>/` by
`scripts/fetch_books.py`; each `.txt` carries a `SOURCE_URL` header. Conversion report:
`Books/_fetch_report.txt` (status: ok=22, fail=0). Several large copyrighted classics were
**deliberately avoided** and are referenced by citation only (see the bottom of this page).

## Operating systems → `Books/operating_systems/`

| File | Source text | Origin (URL) | Provenance |
|------|-------------|--------------|------------|
| `ostep_vm_paging.txt` | *OSTEP*: Paging | pages.cs.wisc.edu/~remzi/OSTEP/vm-paging.pdf | Free online textbook (Arpaci-Dusseau) |
| `ostep_vm_beyondphys.txt` | *OSTEP*: Swapping / beyond physical memory | …/vm-beyondphys.pdf | Free online textbook |
| `ostep_vm_tlbs.txt` | *OSTEP*: TLBs | …/vm-tlbs.pdf | Free online textbook |
| `ostep_cpu_sched.txt` | *OSTEP*: CPU scheduling | …/cpu-sched.pdf | Free online textbook |
| `ostep_cpu_mechanisms.txt` | *OSTEP*: Limited direct execution | …/cpu-mechanisms.pdf | Free online textbook |
| `ostep_threads_sema.txt` | *OSTEP*: Semaphores | …/threads-sema.pdf | Free online textbook |
| `xv6_book.txt` | *xv6: a simple, Unix-like teaching OS* | pdos.csail.mit.edu/6.828/2023/xv6/book-riscv-rev3.pdf | MIT, free (teaching OS) |
| `little_book_of_semaphores.txt` | *The Little Book of Semaphores* (Downey) | greenteapress.com/semaphores/LittleBookOfSemaphores.pdf | Free (Green Tea Press, CC) |

**Feeds:** `14_systems_software_lessons/operating-systems.md` — paging↔RAG, scheduler/cgroups↔token
budgeting, interrupts/syscalls↔tool calls, OOM-killer↔context eviction.

## Linux kernel → `Books/linux_kernel/`

| File | Source text | Origin (URL) | Provenance |
|------|-------------|--------------|------------|
| `ldd3_ch01_intro.txt` | *Linux Device Drivers, 3e* — ch.1 | lwn.net/images/pdf/LDD3/ch01.pdf | CC BY-SA 2.0 (LWN-hosted) |
| `ldd3_ch02_modules.txt` | LDD3 — ch.2 (modules) | …/ch02.pdf | CC BY-SA 2.0 |
| `ldd3_ch03_char.txt` | LDD3 — ch.3 (char drivers) | …/ch03.pdf | CC BY-SA 2.0 |
| `ldd3_ch15_memmap.txt` | LDD3 — ch.15 (memory mapping) | …/ch15.pdf | CC BY-SA 2.0 |
| `lkmpg.txt` | *Linux Kernel Module Programming Guide* | sysprog21.github.io/lkmpg/ | Free/open (maintained edition) |
| `ebpf_what_is.txt` | *What is eBPF?* (eBPF Foundation) | ebpf.io/what-is-ebpf/ | Free documentation |

**Feeds:** `14_systems_software_lessons/linux-kernel.md` — eBPF↔runtime *verified* skill injection
(the #1 mapping), LKMs↔hot-plug skills, namespaces↔isolation, RCU↔lock-free memory, VFS↔uniform
retrieval.

## Compilers → `Books/compilers/`

| File | Source text | Origin (URL) | Provenance |
|------|-------------|--------------|------------|
| `crenshaw_01_intro.txt` | *Let's Build a Compiler* — pt.1 (Crenshaw) | compilers.iecc.com/crenshaw/tutor1.txt | Free (long-circulated tutorial) |
| `crenshaw_02_expr.txt` | Crenshaw — pt.2 (expression parsing) | …/tutor2.txt | Free |
| `crenshaw_05_control.txt` | Crenshaw — pt.5 (control structures) | …/tutor5.txt | Free |
| `wirth_compiler_construction_1.txt` | Wirth, *Compiler Construction* — vol.1 | people.inf.ethz.ch/wirth/CompilerConstruction/…1.pdf | Free (author-hosted) |
| `wirth_compiler_construction_2.txt` | Wirth, *Compiler Construction* — vol.2 | …CompilerConstruction2.pdf | Free (author-hosted) |
| `ghuloum_incremental.txt` | *An Incremental Approach to Compiler Construction* (Ghuloum) | scheme2006.cs.uchicago.edu/11-ghuloum.pdf | Free (conference paper) |
| `crafting_interpreters_map.txt` | *Crafting Interpreters* — "A Map of the Territory" (Nystrom) | craftinginterpreters.com/a-map-of-the-territory.html | Free online edition |

**Feeds:** `14_systems_software_lessons/compilers.md` — parse/reason/render, IR-SSA↔thought-IR,
passes↔reasoning pruning, JIT+PGO↔memoized reasoning, register allocation↔context slots,
type systems↔verification.

> Note: `crafting_interpreters_treewalk.txt` resolved to a short stub page (~1 KB) and is not relied
> on; the substantive *Crafting Interpreters* material is in `crafting_interpreters_map.txt`.

## Deliberately NOT acquired (copyrighted — cited by reference only)

The Dragon Book (Aho et al.); *Understanding the Linux Kernel* (Bovet & Cesati); *Linux Kernel
Development* (Love); *Operating System Concepts* (Silberschatz). These are referenced in prose where
relevant but were **not** downloaded, as no free/legal full-text edition exists.

## Connections

- Consumed by [`14_systems_software_lessons/`](../14_systems_software_lessons/) (operating-systems,
  linux-kernel, compilers).
- Companion source docs: [`reading-list.md`](reading-list.md) (papers/articles) and
  [`bibliography.md`](bibliography.md) (full citation aggregate).
