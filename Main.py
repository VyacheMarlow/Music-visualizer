import tkinter as tk
import pygame
from PIL import Image, ImageTk
import os
import random
import librosa
import threading

pygame.mixer.init()


class Equalizer(tk.Canvas):
    """Класс визуализатора (эквалайзера)"""

    def __init__(self, parent, num_bars=30, **kwargs):
        super().__init__(parent, **kwargs)
        self.num_bars = num_bars
        self.bars = []
        self.is_playing = False
        self.bg_color = kwargs.get("bg", "#1e1e1e")

        self.bind("<Configure>", self.draw_initial_bars)

    def draw_initial_bars(self, event=None):
        self.delete("all")
        self.bars = []
        w = self.winfo_width()
        h = self.winfo_height()
        bar_width = w / self.num_bars

        for i in range(self.num_bars):
            # Создаем прямоугольники (столбики)
            x0 = i * bar_width + 2
            y0 = h
            x1 = (i + 1) * bar_width - 2
            y1 = h - 10  # Начальная минимальная высота

            bar = self.create_rectangle(x0, y0, x1, y1, fill="#00FF99", outline="")
            self.bars.append(bar)

        if not self.is_playing:
            self.animate()

    def animate(self):
        """Анимация движения столбиков"""
        h = self.winfo_height()

        for bar in self.bars:
            if self.is_playing:
                # Если музыка играет, столбики прыгают высоко
                target_h = random.randint(10, h - 10)
                color = random.choice(["#00FF99", "#00CCFF", "#CC00FF"])
            else:
                # Если тишина, они чуть-чуть подергиваются
                target_h = random.randint(2, 8)
                color = "#444444"

            x0, _, x1, _ = self.coords(bar)
            self.coords(bar, x0, h - target_h, x1, h)
            self.itemconfig(bar, fill=color)

        # Скорость анимации
        self.after(80, self.animate)


class SoundBlock(tk.Frame):
    def __init__(self, parent, block_id, image_path, sound_folder, app_ref):
        super().__init__(parent, borderwidth=2, relief="groove", padx=5, pady=5, bg="#3c3c3c")
        self.app_ref = app_ref

        try:
            if os.path.exists(image_path):
                original_image = Image.open(image_path)
                resized_image = original_image.resize((150, 150))
                self.photo = ImageTk.PhotoImage(resized_image)
                self.img_label = tk.Label(self, image=self.photo, bg="#3c3c3c")
            else:
                raise FileNotFoundError
        except Exception:
            self.img_label = tk.Label(self, text=f"Блок {block_id}", bg="#505050", fg="white", width=20, height=10)
        self.img_label.pack(pady=5)

        buttons_frame = tk.Frame(self, bg="#3c3c3c")
        buttons_frame.pack()

        for i in range(1, 9):
            path = os.path.join(sound_folder, f"block{block_id}_{i}.wav")
            btn = tk.Button(buttons_frame, text=str(i), width=3, bg="#505050", fg="white",
                            activebackground="#666666", font=("Arial", 9, "bold"),
                            command=lambda p=path: self.handle_oneshot(p))
            row, col = (0 if i <= 4 else 1), (i - 1) % 4
            btn.grid(row=row, column=col, padx=2, pady=2)

    def handle_oneshot(self, path):
        if os.path.exists(path):
            try:
                pygame.mixer.Sound(path).play()
                self.app_ref.flash_random_color()
            except Exception as e:
                print(f"Ошибка: {e}")


class LoopSection(tk.Frame):
    def __init__(self, parent, title, sound_prefix, sound_folder, app_ref):
        super().__init__(parent, borderwidth=1, relief="raised", padx=10, pady=10, bg="#2b2b2b")
        self.app_ref = app_ref

        tk.Label(self, text=title, font=("Arial", 14, "bold"), bg="#2b2b2b", fg="#4CAF50").pack()
        self.bpm_label = tk.Label(self, text="BPM: --", font=("Courier New", 12, "bold"), bg="#2b2b2b", fg="#00FF99")
        self.bpm_label.pack(pady=5)

        grid_frame = tk.Frame(self, bg="#2b2b2b")
        grid_frame.pack()

        self.active_sounds = {}
        for i in range(1, 5):
            path = os.path.join(sound_folder, f"{sound_prefix}_{i}.wav")
            btn = tk.Button(grid_frame, text=f"{i}", width=5, height=2, bg="#404040", fg="white",
                            font=("Arial", 10, "bold"))
            btn.config(command=lambda b=btn, p=path, idx=i: self.toggle_loop(b, p, idx))
            btn.grid(row=(i - 1) // 2, column=(i - 1) % 2, padx=5, pady=5)

    def toggle_loop(self, btn, path, index):
        if index in self.active_sounds:
            self.active_sounds[index].stop()
            del self.active_sounds[index]
            btn.config(bg="#404040")
            if not self.active_sounds:
                self.bpm_label.config(text="BPM: --")
                self.app_ref.check_activity()
        else:
            if os.path.exists(path):
                sound = pygame.mixer.Sound(path)
                sound.play(loops=-1)
                self.active_sounds[index] = sound
                btn.config(bg="#4CAF50")
                self.app_ref.eq.is_playing = True
                self.bpm_label.config(text="Analyzing...")
                threading.Thread(target=self.analyze_and_sync, args=(path, index), daemon=True).start()

    def analyze_and_sync(self, path, index):
        try:
            y, sr = librosa.load(path)
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            bpm_value = int(float(tempo))
            self.bpm_label.config(text=f"BPM: {bpm_value}")
            beat_ms = int(60000 / bpm_value)
            self.run_beat_loop(index, beat_ms)
        except:
            self.bpm_label.config(text="BPM: Error")

    def run_beat_loop(self, index, interval):
        if index in self.active_sounds:
            self.app_ref.flash_random_color()
            self.after(interval, lambda: self.run_beat_loop(index, interval))


class DJApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Музыкальный редактор")
        self.geometry("1100x800")
        self.configure(bg="#1e1e1e")

        self.default_bg = "#1e1e1e"
        self.colors = ["#FF0055", "#00FF99", "#00CCFF", "#FFFF33", "#CC00FF", "#FF9900"]

        base_dir = os.path.dirname(__file__)
        self.snd_dir = os.path.join(base_dir, "assets", "sounds")
        self.img_dir = os.path.join(base_dir, "assets", "img")

        self.main_container = tk.Frame(self, bg=self.default_bg)
        self.main_container.pack(fill="both", expand=True)

        # Левая часть
        self.left_side = tk.Frame(self.main_container, bg=self.default_bg)
        self.left_side.pack(side="left", fill="both", expand=True, padx=20, pady=20)

        # Верхняя сетка блоков
        self.blocks_frame = tk.Frame(self.left_side, bg=self.default_bg)
        self.blocks_frame.pack(fill="x")
        for i in range(3):
            block = SoundBlock(self.blocks_frame, i + 1, os.path.join(self.img_dir, f"{i + 1}.jpg"), self.snd_dir, self)
            block.grid(row=0, column=i, padx=10, pady=10, sticky="nsew")
        self.blocks_frame.columnconfigure((0, 1, 2), weight=1)

        # --- ЭКВАЛАЙЗЕР ---
        tk.Label(self.left_side, text="ВИЗУАЛИЗАТОР", bg=self.default_bg, fg="#444444", font=("Arial", 10, "bold")).pack(
            pady=(20, 0))
        self.eq = Equalizer(self.left_side, num_bars=50, bg=self.default_bg, height=150, highlightthickness=0)
        self.eq.pack(fill="x", padx=10, pady=10)

        # Сайдбар
        self.right_sidebar = tk.Frame(self.main_container, bg="#252525", width=280)
        self.right_sidebar.pack(side="right", fill="y")

        tk.Label(self.right_sidebar, text="ТРЕКИ", bg="#252525", fg="#4CAF50", font=("Arial", 18, "bold")).pack(pady=20)
        self.sec1 = LoopSection(self.right_sidebar, "Jack Ü", "Jack Ü", self.snd_dir, self)
        self.sec1.pack(pady=10, padx=20, fill="x")
        self.sec2 = LoopSection(self.right_sidebar, "Skrillex", "Skrillex", self.snd_dir, self)
        self.sec2.pack(pady=10, padx=20, fill="x")
        self.sec3 = LoopSection(self.right_sidebar, "Marshmello", "Marshmello", self.snd_dir, self)
        self.sec3.pack(pady=10, padx=20, fill="x")

        tk.Button(self.right_sidebar, text="STOP ALL", bg="#FF3300", fg="white", font=("Arial", 12, "bold"),
                  command=self.stop_all).pack(side="bottom", fill="x", padx=20, pady=30)

    def flash_random_color(self):
        new_color = random.choice(self.colors)
        self.set_ui_color(new_color)
        self.after(150, lambda: self.set_ui_color(self.default_bg))

    def set_ui_color(self, color):
        for widget in [self, self.main_container, self.left_side, self.blocks_frame]:
            widget.config(bg=color)
        self.eq.config(bg=color)

    def check_activity(self):
        """Проверяет, играет ли что-то, чтобы успокоить эквалайзер"""
        if not self.sec1.active_sounds and not self.sec2.active_sounds:
            self.eq.is_playing = False

    def stop_all(self):
        pygame.mixer.stop()
        self.sec1.active_sounds.clear()
        self.sec2.active_sounds.clear()
        self.sec1.bpm_label.config(text="BPM: --")
        self.sec2.bpm_label.config(text="BPM: --")
        self.eq.is_playing = False
        self.set_ui_color(self.default_bg)


if __name__ == "__main__":
    app = DJApp()
    app.mainloop()