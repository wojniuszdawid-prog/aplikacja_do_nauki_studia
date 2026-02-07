import json
import os
import hashlib
import tkinter as tk
from tkinter import ttk, messagebox

APP_NAME = "BrainGrind"
MAIN_JSON = "quiz_3_przedmioty.json"
PLUS_JSON = "quiz_3_przedmioty_PLUS_interaktywne.json"
STATE_JSON = "app_state.json"

SUBJECTS = [
    "Sieci komputerowe",
    "Programowanie obiektowe (C#)",
    "Statystyka i probabilistyka"
]


def stable_id(subject, topic, q):
    raw = f"{subject}|{topic}|{q.get('type','')}|{q.get('question','')}|{q.get('prompt','')}|{q.get('sentence','')}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def load_json_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_state_structure(state):
    if not isinstance(state, dict):
        state = {}
    if "subjects" not in state or not isinstance(state["subjects"], dict):
        state["subjects"] = {}

    for s in SUBJECTS:
        if s not in state["subjects"] or not isinstance(state["subjects"][s], dict):
            state["subjects"][s] = {"progress_index": 0, "wrong_ids": []}
        else:
            state["subjects"][s].setdefault("progress_index", 0)
            state["subjects"][s].setdefault("wrong_ids", [])
            if not isinstance(state["subjects"][s]["wrong_ids"], list):
                state["subjects"][s]["wrong_ids"] = []
            if not isinstance(state["subjects"][s]["progress_index"], int):
                state["subjects"][s]["progress_index"] = 0

    return state


def load_state():
    if not os.path.exists(STATE_JSON):
        return ensure_state_structure({})
    try:
        with open(STATE_JSON, "r", encoding="utf-8") as f:
            return ensure_state_structure(json.load(f))
    except:
        return ensure_state_structure({})


def save_state(state):
    state = ensure_state_structure(state)
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def normalize_items_from_main(subject_obj):
    out = []
    sname = subject_obj.get("name", "Bez nazwy")
    items = subject_obj.get("items", [])
    if not isinstance(items, list):
        return out

    for item in items:
        if not isinstance(item, dict):
            continue
        tname = item.get("topic", "")
        qid = item.get("id") or stable_id(sname, tname, item)
        normalized = dict(item)
        normalized["id"] = qid
        normalized["_subject"] = sname
        normalized["_topic"] = tname
        out.append(normalized)
    return out


def normalize_items_from_plus(subject_obj):
    out = []
    sname = subject_obj.get("name", "Bez nazwy")
    topics = subject_obj.get("topics", [])
    if not isinstance(topics, list):
        return out

    for topic in topics:
        if not isinstance(topic, dict):
            continue
        tname = topic.get("name", "")
        items = topic.get("items", [])
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            qid = item.get("id") or stable_id(sname, tname, item)
            normalized = dict(item)
            normalized["id"] = qid
            normalized["_subject"] = sname
            normalized["_topic"] = tname
            out.append(normalized)
    return out


class ScrollableFrame(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)

        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.vscroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vscroll.set)

        self.inner = ttk.Frame(self.canvas)

        self.inner_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vscroll.grid(row=0, column=1, sticky="ns")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_inner_configure(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.inner_id, width=event.width)

    def _on_mousewheel(self, event):
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except:
            pass


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title(APP_NAME)
        self.geometry("1020x700")
        self.minsize(980, 640)

        self.state_data = load_state()

        if not os.path.exists(MAIN_JSON):
            messagebox.showerror(APP_NAME, f"Brakuje pliku: {MAIN_JSON}\nWrzuć go do folderu z aplikacją.")
            raise SystemExit(1)
        if not os.path.exists(PLUS_JSON):
            messagebox.showerror(APP_NAME, f"Brakuje pliku: {PLUS_JSON}\nWrzuć go do folderu z aplikacją.")
            raise SystemExit(1)

        try:
            self.data_main = load_json_file(MAIN_JSON)
            self.data_plus = load_json_file(PLUS_JSON)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Nie mogę wczytać JSON:\n{e}")
            raise SystemExit(1)

        self.bank = {s: [] for s in SUBJECTS}
        self._build_bank()

        self.current_subject = None
        self.mode = None
        self.current_list = []
        self.current_pos = 0
        self.current_q = None

        self.container = ttk.Frame(self, padding=12)
        self.container.pack(fill="both", expand=True)

        self.frame_home = ttk.Frame(self.container)
        self.frame_subject = ttk.Frame(self.container)
        self.frame_quiz = ttk.Frame(self.container)

        self._ui_home()
        self._ui_subject_menu()
        self._ui_quiz()

        self.show_frame(self.frame_home)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_bank(self):
        main_subjects = self.data_main.get("subjects", [])
        plus_subjects = self.data_plus.get("subjects", [])

        if not isinstance(main_subjects, list):
            main_subjects = []
        if not isinstance(plus_subjects, list):
            plus_subjects = []

        for subj in main_subjects:
            if not isinstance(subj, dict):
                continue
            sname = subj.get("name")
            if sname in self.bank:
                self.bank[sname].extend(normalize_items_from_main(subj))

        for subj in plus_subjects:
            if not isinstance(subj, dict):
                continue
            sname = subj.get("name")
            if sname in self.bank:
                self.bank[sname].extend(normalize_items_from_plus(subj))

        for s in SUBJECTS:
            self.bank[s] = [q for q in self.bank[s] if isinstance(q, dict)]

    def show_frame(self, frame):
        for f in (self.frame_home, self.frame_subject, self.frame_quiz):
            f.pack_forget()
        frame.pack(fill="both", expand=True)

    def norm_text(self, s):
        return " ".join((s or "").strip().lower().split())

    def compact_text(self, s):
        return "".join((s or "").split()).lower()

    # ---------- HOME ----------
    def _ui_home(self):
        f = self.frame_home

        ttk.Label(f, text=APP_NAME, font=("Segoe UI", 22, "bold")).pack(pady=(10, 6))
        ttk.Label(f, text="Wybierz przedmiot", font=("Segoe UI", 14)).pack(pady=(0, 18))

        btns = ttk.Frame(f)
        btns.pack()

        for s in SUBJECTS:
            ttk.Button(btns, text=s, width=48, command=lambda ss=s: self.open_subject(ss)).pack(pady=7)

        ttk.Separator(f).pack(fill="x", pady=18)

        ttk.Label(
            f,
            text=(
                "Zasady:\n"
                "• 'Cała baza' zapamiętuje, na którym pytaniu skończyłeś.\n"
                "• Źle zrobione pytania wpadają do 'Błędne pytania'.\n"
                "• Błędne znikają dopiero gdy zrobisz je dobrze.\n"
                "• Nic się nie resetuje dopóki nie klikniesz RESET w danym przedmiocie.\n"
                "• Długie pytania mają przewijanie – przyciski zawsze są widoczne na dole."
            ),
            justify="left"
        ).pack(anchor="w")

    def open_subject(self, subject):
        self.current_subject = subject
        self.update_subject_menu()
        self.show_frame(self.frame_subject)

    # ---------- SUBJECT MENU ----------
    def _ui_subject_menu(self):
        f = self.frame_subject

        top = ttk.Frame(f)
        top.pack(fill="x")

        self.lbl_subject_title = ttk.Label(top, text="", font=("Segoe UI", 16, "bold"))
        self.lbl_subject_title.pack(side="left")

        ttk.Button(top, text="Powrót do wyboru przedmiotów", command=self.back_to_home).pack(side="right")

        ttk.Separator(f).pack(fill="x", pady=12)

        self.lbl_stats = ttk.Label(f, text="", font=("Segoe UI", 12))
        self.lbl_stats.pack(anchor="w", pady=(0, 14))

        buttons = ttk.Frame(f)
        buttons.pack(pady=10)

        ttk.Button(buttons, text="Cała baza", width=32, command=self.start_all).grid(row=0, column=0, padx=10, pady=8)
        self.btn_wrong = ttk.Button(buttons, text="Błędne pytania (0)", width=32, command=self.start_wrong)
        self.btn_wrong.grid(row=0, column=1, padx=10, pady=8)

        ttk.Separator(f).pack(fill="x", pady=18)

        ttk.Button(f, text="RESET (tylko ten przedmiot)", width=70, command=self.reset_subject).pack()

    def back_to_home(self):
        self.show_frame(self.frame_home)

    def update_subject_menu(self):
        s = self.current_subject
        all_count = len(self.bank.get(s, []))
        subj_state = self.state_data["subjects"][s]
        wrong_count = len(subj_state["wrong_ids"])
        idx = subj_state["progress_index"]

        if all_count == 0:
            prog = "0/0"
        else:
            prog = f"{min(idx + 1, all_count)}/{all_count}"

        self.lbl_subject_title.config(text=s)
        self.btn_wrong.config(text=f"Błędne pytania ({wrong_count})")
        self.lbl_stats.config(text=f"Postęp (Cała baza): {prog} | Błędne: {wrong_count} | Wszystkich pytań: {all_count}")

    def reset_subject(self):
        s = self.current_subject
        if not messagebox.askyesno("RESET", f"Na pewno zresetować postęp i błędne pytania dla:\n\n{s}?"):
            return

        self.state_data["subjects"][s]["progress_index"] = 0
        self.state_data["subjects"][s]["wrong_ids"] = []
        save_state(self.state_data)
        self.update_subject_menu()
        messagebox.showinfo("RESET", "Zresetowano tylko ten przedmiot ✅")

    # ---------- QUIZ ----------
    def _ui_quiz(self):
        f = self.frame_quiz
        f.grid_rowconfigure(3, weight=1)
        f.grid_columnconfigure(0, weight=1)

        top = ttk.Frame(f)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_columnconfigure(0, weight=1)

        self.lbl_quiz_title = ttk.Label(top, text="", font=("Segoe UI", 14, "bold"))
        self.lbl_quiz_title.grid(row=0, column=0, sticky="w")

        ttk.Button(top, text="Powrót (menu przedmiotu)", command=self.back_to_subject_menu).grid(row=0, column=1, sticky="e")

        info = ttk.Frame(f)
        info.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        info.grid_columnconfigure(0, weight=1)

        self.lbl_pos = ttk.Label(info, text="", font=("Segoe UI", 11))
        self.lbl_pos.grid(row=0, column=0, sticky="w")

        self.lbl_topic = ttk.Label(info, text="", font=("Segoe UI", 10))
        self.lbl_topic.grid(row=1, column=0, sticky="w", pady=(4, 0))

        ttk.Separator(f).grid(row=2, column=0, sticky="ew", pady=10)

        self.scroll_area = ScrollableFrame(f)
        self.scroll_area.grid(row=3, column=0, sticky="nsew")

        bottom = ttk.Frame(f)
        bottom.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        bottom.grid_columnconfigure(1, weight=1)

        ttk.Button(bottom, text="Poprzednie", command=self.prev_question).grid(row=0, column=0, sticky="w")
        ttk.Button(bottom, text="Następne", command=self.next_question).grid(row=0, column=1, sticky="w", padx=(10, 0))

        self.lbl_feedback = ttk.Label(bottom, text="")
        self.lbl_feedback.grid(row=0, column=2, sticky="e", padx=(0, 12))

        self.btn_check = ttk.Button(bottom, text="Sprawdź odpowiedź", command=self.check_answer)
        self.btn_check.grid(row=0, column=3, sticky="e")

    def back_to_subject_menu(self):
        self.update_subject_menu()
        self.show_frame(self.frame_subject)

    def start_all(self):
        s = self.current_subject
        self.mode = "all"
        self.current_list = self.bank.get(s, [])
        if not self.current_list:
            messagebox.showwarning("Brak pytań", "Brak pytań w tej kategorii.")
            return

        idx = self.state_data["subjects"][s]["progress_index"]
        if idx < 0 or idx >= len(self.current_list):
            idx = 0
        self.current_pos = idx
        self.open_question()
        self.show_frame(self.frame_quiz)

    def start_wrong(self):
        s = self.current_subject
        self.mode = "wrong"
        wrong_ids = set(self.state_data["subjects"][s]["wrong_ids"])

        allq = self.bank.get(s, [])
        self.current_list = [q for q in allq if q.get("id") in wrong_ids]

        if not self.current_list:
            messagebox.showinfo("Błędne pytania", "Nie masz żadnych błędnych pytań w tej kategorii ✅")
            return

        self.current_pos = 0
        self.open_question()
        self.show_frame(self.frame_quiz)

    def clear_question_area(self):
        inner = self.scroll_area.inner
        for w in inner.winfo_children():
            w.destroy()

    def show_question_text(self, text):
        inner = self.scroll_area.inner
        txt = tk.Text(inner, height=12, wrap="word")
        txt.insert("1.0", text)
        txt.config(state="disabled")
        txt.pack(fill="x", pady=(0, 10))

    def open_question(self):
        self.clear_question_area()
        s = self.current_subject
        total = len(self.current_list)

        q = self.current_list[self.current_pos]
        self.current_q = q

        mode_name = "Cała baza" if self.mode == "all" else "Błędne pytania"
        self.lbl_quiz_title.config(text=f"{s} — {mode_name}")
        self.lbl_pos.config(text=f"Pytanie: {self.current_pos + 1}/{total}")
        self.lbl_topic.config(text=f"Temat: {q.get('_topic','')} | Typ: {q.get('type','')}")
        self.lbl_feedback.config(text="")

        qtype = q.get("type")

        if qtype == "single_choice":
            self.render_single_choice(q)
        elif qtype == "true_false":
            self.render_true_false(q)
        elif qtype == "flashcard":
            self.render_flashcard(q)
        elif qtype == "open":
            self.render_open(q)
        elif qtype == "multiple_choice":
            self.render_multiple_choice(q)
        elif qtype == "gap_choice":
            self.render_gap_choice(q)
        elif qtype == "order":
            self.render_order(q)
        elif qtype == "match":
            self.render_match(q)
        else:
            self.render_unknown(q)

        self.scroll_area.canvas.yview_moveto(0)

        if self.mode == "all":
            self.state_data["subjects"][s]["progress_index"] = self.current_pos
            save_state(self.state_data)

    # ----- Renderers (wszystko w przewijanym panelu) -----
    def render_single_choice(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("question", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.var_sc = tk.StringVar(value="")
        for opt in q.get("options", []):
            ttk.Radiobutton(inner, text=opt, value=opt, variable=self.var_sc).pack(anchor="w", pady=3)

    def render_true_false(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("question", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.var_tf = tk.StringVar(value="")
        ttk.Radiobutton(inner, text="Prawda", value="true", variable=self.var_tf).pack(anchor="w", pady=3)
        ttk.Radiobutton(inner, text="Fałsz", value="false", variable=self.var_tf).pack(anchor="w", pady=3)

    def render_flashcard(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("question", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.show_question_text(q.get("answer", ""))
        ttk.Label(inner, text="(Fiszka – nie jest oceniana. Kliknij 'Następne' aby iść dalej.)").pack(anchor="w", pady=6)

    def render_open(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("question", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))

        ttk.Label(inner, text="Twoja odpowiedź:").pack(anchor="w", pady=(6, 3))
        self.open_text = tk.Text(inner, height=6, wrap="word")
        self.open_text.pack(fill="x", pady=(0, 10))

        ttk.Label(inner, text="Wskazówka: przy sprawdzaniu ignorujemy wielkość liter i zbędne spacje.").pack(anchor="w")

    def render_multiple_choice(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("question", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.vars_mc = {}
        for opt in q.get("options", []):
            v = tk.BooleanVar(value=False)
            self.vars_mc[opt] = v
            ttk.Checkbutton(inner, text=opt, variable=v).pack(anchor="w", pady=3)

    def render_gap_choice(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("sentence", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.gap_vars = []
        for i, g in enumerate(q.get("gaps", []), start=1):
            row = ttk.Frame(inner)
            row.pack(anchor="w", pady=6, fill="x")
            ttk.Label(row, text=f"Luka {i}:", width=10).pack(side="left")
            var = tk.StringVar(value="")
            combo = ttk.Combobox(row, state="readonly", width=55, textvariable=var, values=g.get("options", []))
            combo.pack(side="left", padx=10)
            self.gap_vars.append(var)

    def render_order(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("prompt", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))

        tiles = q.get("tiles", [])
        self.listbox = tk.Listbox(inner, height=min(14, max(6, len(tiles))))
        for t in tiles:
            self.listbox.insert("end", t)
        self.listbox.pack(fill="x", pady=6)

        btns = ttk.Frame(inner)
        btns.pack(anchor="w", pady=6)
        ttk.Button(btns, text="▲ w górę", command=self.move_up).pack(side="left")
        ttk.Button(btns, text="▼ w dół", command=self.move_down).pack(side="left", padx=8)

        ttk.Label(inner, text="(Zaznacz element na liście i przesuwaj ▲/▼)").pack(anchor="w", pady=4)

    def move_up(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        i = sel[0]
        if i == 0:
            return
        a = self.listbox.get(i - 1)
        b = self.listbox.get(i)
        self.listbox.delete(i - 1, i)
        self.listbox.insert(i - 1, b)
        self.listbox.insert(i, a)
        self.listbox.selection_set(i - 1)

    def move_down(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        i = sel[0]
        if i >= self.listbox.size() - 1:
            return
        a = self.listbox.get(i)
        b = self.listbox.get(i + 1)
        self.listbox.delete(i, i + 1)
        self.listbox.insert(i, b)
        self.listbox.insert(i + 1, a)
        self.listbox.selection_set(i + 1)

    def render_match(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text=q.get("prompt", ""), wraplength=920, justify="left",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        left = q.get("left", [])
        right = q.get("right", [])
        self.match_vars = {}

        for l in left:
            row = ttk.Frame(inner)
            row.pack(fill="x", pady=5)
            ttk.Label(row, text=l, width=35).pack(side="left")
            var = tk.StringVar(value="")
            combo = ttk.Combobox(row, state="readonly", width=65, textvariable=var, values=right)
            combo.pack(side="left", padx=10)
            self.match_vars[l] = var

    def render_unknown(self, q):
        inner = self.scroll_area.inner
        ttk.Label(inner, text="Nieznany typ pytania w JSON", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.show_question_text(json.dumps(q, ensure_ascii=False, indent=2))

    # ----- Checking + wrong logic -----
    def check_answer(self):
        q = self.current_q
        s = self.current_subject
        qtype = q.get("type")
        correct = False

        if qtype == "single_choice":
            chosen = self.var_sc.get()
            correct = (chosen == q.get("answer"))

        elif qtype == "true_false":
            chosen = self.var_tf.get()
            ans = q.get("answer")
            correct = ((chosen == "true" and ans is True) or (chosen == "false" and ans is False))

        elif qtype == "flashcard":
            messagebox.showinfo("Fiszka", "Fiszki nie są oceniane ✅\nKliknij 'Następne' aby przejść dalej.")
            return

        elif qtype == "open":
            user_raw = self.open_text.get("1.0", "end").strip()
            user_n = self.norm_text(user_raw)
            user_c = self.compact_text(user_raw)

            ans_raw = q.get("answer", "")
            if isinstance(ans_raw, list):
                answers_n = [self.norm_text(x) for x in ans_raw]
                answers_c = [self.compact_text(x) for x in ans_raw]
                correct = (user_n in answers_n) or (user_c in answers_c)
            else:
                ans_n = self.norm_text(ans_raw)
                ans_c = self.compact_text(ans_raw)
                correct = (user_n == ans_n) or (user_c == ans_c)

        elif qtype == "multiple_choice":
            chosen = sorted([opt for opt, v in self.vars_mc.items() if v.get()])
            answers = sorted(q.get("answers", []))
            correct = (chosen == answers)

        elif qtype == "gap_choice":
            chosen = [v.get() for v in self.gap_vars]
            gaps = q.get("gaps", [])
            if len(chosen) != len(gaps):
                correct = False
            else:
                correct = True
                for i, g in enumerate(gaps):
                    if chosen[i] != g.get("answer"):
                        correct = False
                        break

        elif qtype == "order":
            chosen = [self.listbox.get(i) for i in range(self.listbox.size())]
            correct = (chosen == q.get("answer_order", []))

        elif qtype == "match":
            pairs = q.get("pairs", {})
            correct = True
            for left, var in self.match_vars.items():
                if var.get() != pairs.get(left):
                    correct = False
                    break

        else:
            messagebox.showwarning("Typ", "Nie umiem ocenić tego typu pytania.")
            return

        qid = q.get("id")
        if not qid:
            qid = stable_id(s, q.get("_topic", ""), q)
            q["id"] = qid

        if correct:
            self.lbl_feedback.config(text="✅ Dobrze")
            self.mark_correct(qid)
        else:
            self.lbl_feedback.config(text="❌ Źle")
            self.mark_wrong(qid)

        expl = q.get("explanation")
        if expl:
            messagebox.showinfo("Wyjaśnienie", expl)

        save_state(self.state_data)
        self.update_subject_menu()

        if self.mode == "wrong" and correct:
            wrong_ids = set(self.state_data["subjects"][s]["wrong_ids"])
            self.current_list = [qq for qq in self.current_list if qq.get("id") in wrong_ids]

            if not self.current_list:
                messagebox.showinfo("Błędne pytania", "Wszystkie błędne pytania masz już poprawione ✅")
                self.back_to_subject_menu()
                return

            if self.current_pos >= len(self.current_list):
                self.current_pos = 0
            self.open_question()

    def mark_wrong(self, qid):
        s = self.current_subject
        wrong = set(self.state_data["subjects"][s]["wrong_ids"])
        wrong.add(qid)
        self.state_data["subjects"][s]["wrong_ids"] = sorted(list(wrong))

    def mark_correct(self, qid):
        s = self.current_subject
        wrong = set(self.state_data["subjects"][s]["wrong_ids"])
        if qid in wrong:
            wrong.remove(qid)
            self.state_data["subjects"][s]["wrong_ids"] = sorted(list(wrong))

    def next_question(self):
        if not self.current_list:
            return
        self.current_pos = (self.current_pos + 1) % len(self.current_list)
        self.open_question()

    def prev_question(self):
        if not self.current_list:
            return
        self.current_pos = (self.current_pos - 1) % len(self.current_list)
        self.open_question()

    def on_close(self):
        save_state(self.state_data)
        self.destroy()


if __name__ == "__main__":
    app = App()
    app.mainloop()
