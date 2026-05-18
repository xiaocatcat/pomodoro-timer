import customtkinter as ctk
import tkinter as tk
import math
import json
import os
import winsound
from datetime import datetime
from tkinter import messagebox

# ── Config ────────────────────────────────────────────────────
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_config.json")

DEFAULT_CONFIG = {
    "work_time": 25,
    "short_break": 5,
    "long_break": 15,
    "long_break_interval": 4,
    "always_on_top": False,
    "theme": "dark",
}

SW = "work"
SS = "short_break"
SL = "long_break"
LABELS = {SW: "🍅 专注", SS: "☕ 短歇", SL: "🌿 长歇"}
COLORS = {SW: "#E74C3C", SS: "#2ECC71", SL: "#3498DB"}
RING = {SW: "#c0392b", SS: "#27ae60", SL: "#2980b9"}


def load():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return {**DEFAULT_CONFIG, **json.load(f)}
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)


def save(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def beep(n=1):
    for _ in range(n):
        try:
            winsound.MessageBeep(winsound.MB_OK)
        except Exception:
            pass


# ── App ────────────────────────────────────────────────────────
class App:
    def __init__(self):
        self.cfg = load()
        ctk.set_appearance_mode(self.cfg["theme"])
        ctk.set_default_color_theme("green")

        self.root = ctk.CTk()
        self.root.title("番茄钟")
        self.root.geometry("400x580")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", self.cfg["always_on_top"])
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        # State
        self.status = SW
        self.remain = self.cfg["work_time"] * 60
        self.running = False
        self.paused = False
        self.pomo = 0
        self.cycle = 0
        self.total_work = 0
        self.sess_start = None
        self.task = ""
        self.task_n = 0

        self._ui()
        self._draw(0)
        # Start tick loop
        self.root.after(200, self._tick)

    # ── UI ─────────────────────────────────────────────────────
    def _bg(self):
        return "#1a1a2e" if ctk.get_appearance_mode() == "Dark" else "#f5f0eb"

    def _ui(self):
        m = ctk.CTkFrame(self.root, fg_color="transparent")
        m.pack(fill="both", expand=True, padx=20, pady=(10, 15))

        # Top row
        t = ctk.CTkFrame(m, fg_color="transparent")
        t.pack(fill="x")
        self.status_lb = ctk.CTkLabel(t, text="", font=("Arial", 15, "bold"))
        self.status_lb.pack(side="left")
        self.cnt_lb = ctk.CTkLabel(t, text="", font=("Arial", 13))
        self.cnt_lb.pack(side="right")

        # ---- Canvas (tomato decoration only) ----
        self.cv = tk.Canvas(m, width=280, height=280, highlightthickness=0, bg=self._bg())
        self.cv.pack(pady=(0, 0))

        # ---- Timer text (Label, NOT on canvas) ----
        self.time_lb = ctk.CTkLabel(m, text="25:00", font=("Arial", 48, "bold"))
        self.time_lb.pack(pady=(0, 0))

        # Stats
        self.st_lb = ctk.CTkLabel(m, text="", font=("Arial", 11), text_color=("gray50", "gray60"))
        self.st_lb.pack(pady=(0, 4))

        # ---- Inline time adjust ----
        ad = ctk.CTkFrame(m, fg_color="transparent")
        ad.pack(pady=(2, 6))

        ctk.CTkLabel(ad, text="🍅", font=("Arial", 14)).pack(side="left", padx=(0, 2))
        self._minus_w = ctk.CTkButton(ad, text="－", width=26, height=24, font=("Arial", 13, "bold"),
                                       corner_radius=12, command=lambda: self._adj("work", -1))
        self._minus_w.pack(side="left")
        self.w_lb = ctk.CTkLabel(ad, text="", font=("Arial", 14, "bold"), width=36)
        self.w_lb.pack(side="left")
        self._plus_w = ctk.CTkButton(ad, text="＋", width=26, height=24, font=("Arial", 13, "bold"),
                                      corner_radius=12, command=lambda: self._adj("work", 1))
        self._plus_w.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(ad, text="☕", font=("Arial", 14)).pack(side="left", padx=(0, 2))
        self._minus_b = ctk.CTkButton(ad, text="－", width=26, height=24, font=("Arial", 13, "bold"),
                                       corner_radius=12, command=lambda: self._adj("break", -1))
        self._minus_b.pack(side="left")
        self.b_lb = ctk.CTkLabel(ad, text="", font=("Arial", 14, "bold"), width=36)
        self.b_lb.pack(side="left")
        self._plus_b = ctk.CTkButton(ad, text="＋", width=26, height=24, font=("Arial", 13, "bold"),
                                      corner_radius=12, command=lambda: self._adj("break", 1))
        self._plus_b.pack(side="left")

        self._adj_lb()

        # ---- Controls ----
        cx = ctk.CTkFrame(m, fg_color="transparent")
        cx.pack(pady=(0, 4))
        self.go_btn = ctk.CTkButton(cx, text="开始", width=120, height=38,
                                     font=("Arial", 16, "bold"), corner_radius=19, command=self._toggle)
        self.go_btn.grid(row=0, column=0, padx=6)
        self.reset_btn = ctk.CTkButton(cx, text="重置", width=80, height=38,
                                        font=("Arial", 14), corner_radius=19,
                                        fg_color="#7F8C8D", hover_color="#6C7A7A", command=self._reset)
        self.reset_btn.grid(row=0, column=1, padx=6)

        # ---- Task ----
        tf = ctk.CTkFrame(m, fg_color="transparent")
        tf.pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(tf, text="📋", font=("Arial", 13)).pack(side="left", padx=(0, 4))
        self.te = ctk.CTkEntry(tf, placeholder_text="当前专注任务...", font=("Arial", 12), height=26)
        self.te.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.tn_lb = ctk.CTkLabel(tf, text="", font=("Arial", 12), width=36)
        self.tn_lb.pack(side="right")
        self.te.bind("<KeyRelease>", lambda e: self._task_changed())

        # ---- Settings link ----
        ctk.CTkButton(m, text="⚙️ 更多设置", width=70, height=24, font=("Arial", 10),
                      corner_radius=12, fg_color="transparent", text_color=("gray40", "gray60"),
                      hover_color=("gray90", "gray25"), command=self._settings).pack(pady=(4, 0))

    # ── Time adjust ────────────────────────────────────────────
    def _adj(self, which, delta):
        if which == "work":
            n = max(1, min(180, self.cfg["work_time"] + delta))
            if n == self.cfg["work_time"]:
                return
            self.cfg["work_time"] = n
            if not self.running and self.status == SW:
                self.remain = n * 60
        else:
            n = max(1, min(30, self.cfg["short_break"] + delta))
            if n == self.cfg["short_break"]:
                return
            self.cfg["short_break"] = n
            if not self.running and self.status == SS:
                self.remain = n * 60
        save(self.cfg)
        self._adj_lb()
        self._update()

    def _adj_lb(self):
        self.w_lb.configure(text=f"{self.cfg['work_time']}分")
        self.b_lb.configure(text=f"{self.cfg['short_break']}分")

    # ── Tomato drawing ─────────────────────────────────────────
    def _draw(self, progress):
        try:
            c = self.cv
            c.delete("all")
            mode = ctk.get_appearance_mode()
            bg = self._bg()
            c.configure(bg=bg)
            cx, cy = 140, 140

            # Ring background
            rr, rw = 108, 7
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          outline="#3d3d5c" if mode == "Dark" else "#ddd5d0", width=rw)

            # Progress arc
            if progress > 0.001:
                ang = int(360 * progress)
                c.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                             start=90, extent=-ang, outline=RING.get(self.status, "#c0392b"),
                             width=rw, style="arc", capstyle="round")

            # Tomato body
            tw, th = 80, 65
            s = "#2a2a3e" if mode == "Dark" else "#d0c8c0"
            c.create_oval(cx - tw + 3, cy - th + 3, cx + tw + 3, cy + th + 3, fill=s, outline="")
            c.create_oval(cx - tw, cy - th, cx + tw, cy + th,
                          fill="#E74C3C", outline="#C0392B", width=2)
            c.create_oval(cx - tw + 12, cy - th + 8, cx - 6, cy - 12,
                          fill="#F1948A", outline="")

            # Top crease
            c.create_arc(cx - 25, cy - th - 4, cx + 25, cy - th + 28,
                         start=180, extent=180, fill="#B03A2E", outline="#A93226", width=1)

            # Stem
            c.create_line(cx - 2, cy - th + 2, cx - 4, cy - th - 16, width=4, fill="#2ECC71", capstyle="round")
            c.create_line(cx + 2, cy - th + 2, cx + 4, cy - th - 14, width=3, fill="#27AE60", capstyle="round")

            # Leaves
            for pts in [
                (cx - 16, cy - th + 6, cx - 30, cy - th - 4, cx - 10, cy - th + 16),
                (cx + 16, cy - th + 6, cx + 30, cy - th - 4, cx + 10, cy - th + 16),
                (cx - 6, cy - th + 10, cx - 18, cy - th + 4, cx - 4, cy - th + 18),
                (cx + 6, cy - th + 10, cx + 18, cy - th + 4, cx + 4, cy - th + 18),
            ]:
                c.create_polygon(pts, fill="#27AE60", outline="#1E8449", width=1, smooth=True)
        except Exception:
            pass  # canvas drawing error, timer label still works

    # ── Display ────────────────────────────────────────────────
    def _update(self):
        try:
            total = self._total()
            prog = (total - self.remain) / total if total > 0 else 0

            # Timer label (independent of canvas)
            m, s = self.remain // 60, self.remain % 60
            self.time_lb.configure(text=f"{m:02d}:{s:02d}")

            # Canvas (may fail silently)
            self._draw(prog)

            # Status
            self.status_lb.configure(text=LABELS.get(self.status, ""),
                                     text_color=COLORS.get(self.status, "#E74C3C"))
            self.cnt_lb.configure(text=f"🍅 {self.pomo}")

            # Stats
            h, mm = self.total_work // 3600, (self.total_work % 3600) // 60
            self.st_lb.configure(text=f"今日专注 {h}小时{mm}分")

            # Task
            self.tn_lb.configure(text=f"×{self.task_n}" if self.task else "")
        except Exception:
            pass

    def _total(self):
        km = {SW: "work_time", SS: "short_break", SL: "long_break"}
        return self.cfg.get(km.get(self.status, "work_time"), 25) * 60

    # ── Timer ──────────────────────────────────────────────────
    def _toggle(self):
        if not self.running:
            self.running = True
            self.paused = False
            self.sess_start = datetime.now()
            self.go_btn.configure(text="暂停")
            beep(1)
        else:
            self.paused = not self.paused
            self.go_btn.configure(text="继续" if self.paused else "暂停")
            if self.paused and self.sess_start:
                self.remain = max(0, int(self._total() - (datetime.now() - self.sess_start).total_seconds()))
            else:
                self.sess_start = datetime.now()

    def _reset(self):
        self.running = False
        self.paused = False
        self.remain = self._total()
        self.sess_start = None
        self.go_btn.configure(text="开始")
        self._update()

    def _finish(self):
        self.running = False
        self.paused = False
        self.go_btn.configure(text="开始")
        beep(6)

        if self.status == SW:
            self.pomo += 1
            if self.sess_start:
                self.total_work += min(int((datetime.now() - self.sess_start).total_seconds()), self._total())
            if self.task:
                self.task_n += 1

            self.cycle += 1
            if self.cycle >= self.cfg["long_break_interval"]:
                self.status = SL
                self.cycle = 0
            else:
                self.status = SS

            self.remain = self._total()
            self._update()
            self._flash(f"🎉 完成一个番茄！\n"
                        + (f"「{self.task}」+1\n" if self.task else "")
                        + f"今日 {self.pomo}个 · {self.total_work // 60}分钟\n\n"
                        + f"☕ 休息 {self.remain // 60}分钟")
        else:
            self.status = SW
            self.remain = self._total()
            self._update()
            beep(4)
            self._flash(f"⏰ 休息结束！🍅 新番茄开始！\n今日已完成 {self.pomo} 个番茄")

    def _flash(self, msg):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            messagebox.showinfo("🍅 番茄钟", msg, parent=self.root)
        except Exception:
            pass

    def _tick(self):
        try:
            if self.running and not self.paused and self.sess_start:
                elapsed = (datetime.now() - self.sess_start).total_seconds()
                nr = max(0, int(self._total() - elapsed))
                if nr != self.remain:
                    self.remain = nr
                    self._update()
                    if self.remain <= 0:
                        self._finish()
        except Exception:
            pass
        self.root.after(200, self._tick)

    # ── Task ───────────────────────────────────────────────────
    def _task_changed(self):
        t = self.te.get().strip()
        if t != self.task:
            self.task = t
            self.task_n = 0
            self._update()

    # ── Settings ───────────────────────────────────────────────
    def _settings(self):
        w = ctk.CTkToplevel(self.root)
        w.title("更多设置")
        w.geometry(f"320x280+{self.root.winfo_x() + 30}+{self.root.winfo_y() + 30}")
        w.resizable(False, False)
        w.transient(self.root)
        w.grab_set()

        ctk.CTkLabel(w, text="⚙️ 更多设置", font=("Arial", 16, "bold")).pack(pady=(10, 6))

        f = ctk.CTkFrame(w, fg_color="transparent")
        f.pack(fill="x", padx=25)

        fields = [("🌿 长歇 (分钟)", "long_break", 1, 60), ("🔄 长歇间隔", "long_break_interval", 1, 20)]
        ents = {}
        for lab, key, mn, mx in fields:
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", pady=3)
            ctk.CTkLabel(r, text=lab, width=110, anchor="w", font=("Arial", 12)).pack(side="left")
            v = ctk.StringVar(value=str(self.cfg[key]))
            ctk.CTkEntry(r, width=50, textvariable=v, font=("Arial", 12)).pack(side="right")
            ents[key] = (v, mn, mx)

        cb = ctk.CTkFrame(f, fg_color="transparent")
        cb.pack(fill="x", pady=(6, 0))
        tv = ctk.BooleanVar(value=self.cfg["always_on_top"])
        ctk.CTkCheckBox(cb, text="窗口置顶", variable=tv, font=("Arial", 12)).pack(anchor="w")

        thf = ctk.CTkFrame(cb, fg_color="transparent")
        thf.pack(fill="x", pady=(4, 0))
        ctk.CTkLabel(thf, text="主题", font=("Arial", 12)).pack(side="left", padx=(0, 10))
        thv = ctk.StringVar(value=self.cfg["theme"])
        ctk.CTkOptionMenu(thf, values=["dark", "light"], variable=thv, width=80, font=("Arial", 12)).pack(side="right")

        def save():
            try:
                for key, (v, mn, mx) in ents.items():
                    val = int(v.get().strip())
                    if val < mn or val > mx:
                        raise ValueError
                    self.cfg[key] = val
                self.cfg["always_on_top"] = tv.get()
                self.cfg["theme"] = thv.get()
                save(self.cfg)
                ctk.set_appearance_mode(self.cfg["theme"])
                self.root.attributes("-topmost", self.cfg["always_on_top"])
                if not self.running:
                    self.remain = self._total()
                    self._update()
                w.destroy()
            except (ValueError, AttributeError):
                messagebox.showerror("错误", "请输入有效数字", parent=w)

        bt = ctk.CTkFrame(w, fg_color="transparent")
        bt.pack(pady=(12, 10))
        ctk.CTkButton(bt, text="保存", width=80, corner_radius=14, font=("Arial", 12), command=save).pack(side="left", padx=5)
        ctk.CTkButton(bt, text="取消", width=80, corner_radius=14, font=("Arial", 12),
                      fg_color="#7F8C8D", hover_color="#6C7A7A", command=w.destroy).pack(side="left", padx=5)

    # ── Close ──────────────────────────────────────────────────
    def _close(self):
        self.running = False
        save(self.cfg)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
