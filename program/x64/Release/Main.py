import math
import ast
import subprocess
import numpy as np
import threading

import tkinter as tk
from tkinter import ttk
from tkinter import colorchooser
from tkinter import filedialog
import tkinter.messagebox

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from scipy.spatial import ConvexHull
from scipy.spatial import cKDTree

iterX=0
iterY=0
iterZ=0

##############################
### Окно создания изолиний ###
##############################

######################
### Настройки окна ###
######################

# Создание окна
window = tk.Tk()
window.title("Изолинии")
window.geometry("1600x1000+0+0")

# Настройка окна через grid
window.grid_rowconfigure(0, weight=1)
window.grid_columnconfigure(0, weight=4)  # График - 4 части
window.grid_columnconfigure(1, weight=2)  # Виджеты - 2 части

# Фрейм для графика (слева)
plot_frame = tk.Frame(window, borderwidth=1)
plot_frame.grid(row=0, column=0, sticky="nsew", padx=(4, 2), pady=5)

# Фрейм для виджетов (справа) - с прокруткой
right_container = tk.Frame(window, borderwidth=2)
right_container.grid(row=0, column=1, sticky="nsew", padx=(2, 4), pady=5)
right_container.grid_rowconfigure(0, weight=1)
right_container.grid_columnconfigure(0, weight=1)

# Canvas и Scrollbar для прокрутки
widget_canvas = tk.Canvas(right_container, highlightthickness=0)
scrollbar = ttk.Scrollbar(right_container, orient="vertical", command=widget_canvas.yview)
widget_canvas.configure(yscrollcommand=scrollbar.set)

widget_canvas.grid(row=0, column=0, sticky="nsew")
scrollbar.grid(row=0, column=1, sticky="ns")

# Фрейм для виджетов (внутри canvas)
widget_frame = tk.Frame(widget_canvas)
canvas_window = widget_canvas.create_window((0, 0), window=widget_frame, anchor="nw")


# Настройка области прокрутки
def _configure_scroll_region(event=None):
    widget_canvas.configure(scrollregion=widget_canvas.bbox("all"))


def _configure_canvas_width(event):
    widget_canvas.itemconfig(canvas_window, width=event.width)


widget_frame.bind("<Configure>", _configure_scroll_region)
widget_canvas.bind("<Configure>", _configure_canvas_width)


# Настройка колесика мыши
def _on_mousewheel(event):
    # Проверка границ прокрутки
    if widget_canvas.yview() == (0.0, 1.0):  # Весь контент виден
        return

    # Направление для Линукс
    if event.num == 4:  # Linux: колесико вверх
        delta = -1
    elif event.num == 5:  # Linux: колесико вниз
        delta = 1
    else:  # Для прочих ОС
        delta = int(-1 * (event.delta / 120))

    widget_canvas.yview_scroll(delta, "units")


# Привязываем к основным элементам (для всех ОС)
widget_canvas.bind("<MouseWheel>", _on_mousewheel)  # Windows/Mac
widget_canvas.bind("<Button-4>", _on_mousewheel)  # Linux (вверх)
widget_canvas.bind("<Button-5>", _on_mousewheel)  # Linux (вниз)

widget_frame.bind("<MouseWheel>", _on_mousewheel)  # Windows/Mac
widget_frame.bind("<Button-4>", _on_mousewheel)  # Linux (вверх)
widget_frame.bind("<Button-5>", _on_mousewheel)  # Linux (вниз)


# Рекурсивная привязка ко всем виджетам
def _bind_to_all_children(*args):

    def _recursive_bind(widget):
        try:
            widget.bind("<MouseWheel>", _on_mousewheel)
            widget.bind("<Button-4>", _on_mousewheel)
            widget.bind("<Button-5>", _on_mousewheel)
        except (tk.TclError, AttributeError):
            # Игнорируем ошибки для виджетов, которые не поддерживают bind
            pass

        for child in widget.winfo_children():
            _recursive_bind(child)

    _recursive_bind(widget_frame)
    # Периодически повторяем для новых виджетов
    window.after(500, _bind_to_all_children, ())  # Каждые 500 мс


# Запускаем автоматическую привязку
window.after(100, _bind_to_all_children,())

# График
fig = Figure(figsize=(8, 6))
ax = fig.add_subplot(111)

canvas = FigureCanvasTkAgg(fig, master=plot_frame)
canvas_widget = canvas.get_tk_widget()
canvas.get_tk_widget().pack(fill='both', expand=True)

###########################
### Элементы управления ###
###########################

# ==================== ОБЩАЯ ФУНКЦИЯ ВАЛИДАЦИИ ====================
# В начале файла, после импортов, до всех секций

def validate_number(P):
    """Проверяет, что вводимое значение - число (разрешает минус, точку, запятую)"""
    if P == "" or P == "-":
        return True
    for ch in P:
        if not (ch.isdigit() or ch in '-.,'):
            return False
    if P.count('-') > 1:
        return False
    if '-' in P and P[0] != '-':
        return False
    if P.count('.') + P.count(',') > 1:
        return False
    return True

# Регистрируем один раз для всего окна
validate_cmd = window.register(validate_number)

# Глобальные флаги для управления отрисовкой
redraw_flag = False
first_draw_completed = False

###########################################
### Секция: Параметры уравнения и сетки ###
###########################################

# Контейнер для секции (заголовок + содержимое)
main_section = ttk.Frame(widget_frame)
main_section.pack(fill='x', padx=10, pady=5)

# Переменная для отслеживания видимости секции
main_visible = tk.BooleanVar(value=True)

# Заголовок секции с кнопкой сворачивания
main_header = ttk.Frame(main_section)
main_header.pack(fill='x')

ttk.Label(main_header, text="Параметры уравнения и сетки", font=('Arial', 10, 'bold')).pack(side='left')

toggle_main_btn = ttk.Button(main_header, text="▼", width=3, command=lambda: toggle_main_section())
toggle_main_btn.pack(side='right')

# Основной фрейм секции (содержимое)
main_frame = ttk.LabelFrame(main_section, padding=10)
main_frame.pack(fill='x', pady=(5, 0))

# ==================== 1. Блок работы с файлом сетки ====================

# Переменные для файлового ввода
grid_from_file_var = tk.BooleanVar(value=False) # Флаг выбора режима файл/уравнение
grid_file_path = tk.StringVar(value="") # Путь к файлу
grid_file_valid = False # Флаг корректности файла


# Функция проверки файла сетки
def validate_grid_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f if line.strip()]

            if len(lines) < 2:
                tk.messagebox.showerror("Ошибка", "Входной файл испорчен")
                return False

            # Первая строка - количество строк и столбцов
            first_line = lines[0].split()
            if len(first_line) != 2:
                tk.messagebox.showerror("Ошибка", "Входной файл испорчен")
                return False

            try:
                rows = int(first_line[0])
                cols = int(first_line[1])
            except ValueError:
                tk.messagebox.showerror("Ошибка", "Входной файл испорчен")
                return False

            if rows <= 0 or cols <= 0:
                tk.messagebox.showerror("Ошибка", "Входной файл испорчен")
                return False

            # Проверка количества точек
            expected_points = rows * cols
            actual_points = len(lines) - 1

            if actual_points != expected_points:
                tk.messagebox.showerror("Ошибка",
                    f"Несоответствие количества точек:\n"
                    f"Ожидается: {rows} × {cols} = {expected_points} точек\n"
                    f"Фактически: {actual_points} точек")
                return False

            # Проверка строк с данными
            for i, line in enumerate(lines[1:], start=2):
                parts = line.split()
                if len(parts) != 3:
                    tk.messagebox.showerror("Ошибка", "Входной файл испорчен")
                    return False

                try:
                    float(parts[0])
                    float(parts[1])
                    float(parts[2])
                except ValueError:
                    tk.messagebox.showerror("Ошибка", "Входной файл испорчен")
                    return False

        tk.messagebox.showinfo("Успех", f"Файл загружен: {rows} × {cols}")
        return True

    except FileNotFoundError:
        tk.messagebox.showerror("Ошибка", f"Файл не найден:\n{file_path}")
        return False
    except PermissionError:
        tk.messagebox.showerror("Ошибка", f"Нет доступа к файлу:\n{file_path}")
        return False
    except Exception as e:
        tk.messagebox.showerror("Ошибка", f"Не удалось прочитать файл:\n{str(e)}")
        return False


# Функция выбора файла
def choose_grid_file():
    global grid_file_valid

    file_path = tk.filedialog.askopenfilename(
        title="Выберите файл с сеткой",
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
    )

    if file_path:
        if validate_grid_file(file_path):
            grid_file_path.set(file_path)
            file_path_label.config(text=file_path, fg='green')
            grid_file_valid = True
            if build_button:
                build_button.config(state='normal')
        else:
            grid_file_path.set("")
            file_path_label.config(text="Файл не выбран (ошибка валидации)", fg='red')
            grid_file_valid = False
            if build_button:
                build_button.config(state='disabled')


def show_file_help():
    """Показывает окно с требованиями к файлу сетки"""
    help_window = tk.Toplevel(window)
    help_window.title("Требования к файлу сетки")
    help_window.geometry("600x500")
    help_window.transient(window)
    help_window.grab_set()

    # Центровка окна
    help_window.update_idletasks()
    x = (help_window.winfo_screenwidth() // 2) - (600 // 2)
    y = (help_window.winfo_screenheight() // 2) - (500 // 2)
    help_window.geometry(f"600x500+{x}+{y}")

    # Текст помощи
    help_text = """
Требования к файлу сетки:

┌─────────────────────────────────────────────────────────────────┐
│ 1. Первая строка содержит два положительных целых числа:        │
│    <количество_строк> <количество_столбцов>                     │
│    Пример: 6 6                                                  │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ 2. Последующие строки содержат координаты узлов:                │
│    <x> <y> <z>                                                  │
│    Пример: -5.0 5.0 -25.0                                       │
│                                                                 │
│    ❗ Разделитель целой и дробной части - ТОЧКА (.)             │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ 3. ВАЖНО: Направление обхода МОЖЕТ БЫТЬ ЛЮБЫМ!                  │
│                                                                 │
│    ✓ Строки могут идти сверху вниз ИЛИ снизу вверх              │
│    ✓ Внутри строки x могут возрастать ИЛИ убывать               │
│    ✓ Столбцы могут идти слева направо ИЛИ справа налево         │
│                                                                 │
│    Главное условие:                                             │
│    → В каждой строке x строго МОНОТОННЫ (все время ↑ или все ↓) │
│    → В каждом столбце y строго МОНОТОННЫ (все время ↑ или все ↓)│
│    → Нет перемешивания значений внутри строки/столбца           │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ 4. Сетка НЕ ОБЯЗАТЕЛЬНО прямоугольная!                          │
│                                                                 │
│    ✓ Узлы могут быть расположены произвольно                    │
│    ✓ Четырехугольники могут быть любой выпуклой формы           │
│    ✓ Допускаются трапеции, параллелограммы, искривленные сетки  │
│    ✗ Вырожденные элементы (нулевой площади) крайне нежелательны │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ 5. Пример произвольной сетки 3×3:                               │
│                                                                 │
│ 3 3                                                             │
│ -5.0 5.0 -25.0     ← левый верхний угол                         │
│ -2.0 5.2 -10.4     ← правее, но y чуть ниже                     │
│ 4.8 4.9 23.52      ← еще правее и ниже                          │
│ -4.9 2.8 -13.72                                                 │
│ 0.0 3.0 0.0                                                     │
│ 5.1 2.7 13.77                                                   │
│ -5.1 -2.9 14.79                                                 │
│ -0.5 -3.0 1.5                                                   │
│ 4.9 -2.8 -13.72    ← правый нижний угол                         │
└─────────────────────────────────────────────────────────────────┘
"""

    # Фрейм для прокрутки
    text_frame = tk.Frame(help_window)
    text_frame.pack(fill='both', expand=True, padx=10, pady=10)

    # Текстовое поле с прокруткой
    text_widget = tk.Text(text_frame, wrap='word', font=('Courier', 9))
    scrollbar = ttk.Scrollbar(text_frame, orient='vertical', command=text_widget.yview)
    text_widget.configure(yscrollcommand=scrollbar.set)

    text_widget.pack(side='left', fill='both', expand=True)
    scrollbar.pack(side='right', fill='y')

    # Вставляем текст
    text_widget.insert('1.0', help_text)
    text_widget.configure(state='disabled')  # Блокируем редактирование

    # Кнопка закрытия
    btn_frame = tk.Frame(help_window)
    btn_frame.pack(fill='x', padx=10, pady=(0, 10))

    close_btn = ttk.Button(btn_frame, text="Закрыть", command=help_window.destroy)
    close_btn.pack()


# Чекбокс ввода сетки из файла
grid_checkbox = tk.Checkbutton(
    main_frame,
    text="Ввод сетки из файла",
    variable=grid_from_file_var,
    command=lambda: toggle_grid_input_mode()
)
grid_checkbox.pack(anchor='w', pady=(0, 10))

# Блок выбора файла (скрыт по умолчанию)
file_block = tk.Frame(main_frame)

# Верхняя строка с кнопками
file_buttons_frame = tk.Frame(file_block)
file_buttons_frame.pack(anchor='w', fill='x', pady=(0, 5))

choose_file_btn = ttk.Button(file_buttons_frame, text="📁 Выбрать файл сетки", command=choose_grid_file)
choose_file_btn.pack(side='left')

help_file_btn = ttk.Button(file_buttons_frame, text="❓ Help", command=show_file_help)
help_file_btn.pack(side='left', padx=(10, 0))

file_path_label = tk.Label(
    file_block,
    text="Файл не выбран",
    font=('Arial', 8),
    fg='gray',
    wraplength=400
)
file_path_label.pack(anchor='w', pady=(5, 0))

file_block.pack_forget()

# ==================== 2. Блок уравнения ====================

equation_block = tk.Frame(main_frame)
equation_block.pack(anchor='w', fill='x', pady=(0, 10))

# Заголовок
tk.Label(equation_block, text="Уравнение:").pack(anchor='w', padx=10, pady=(10, 5))

# Список уравнений
EQUATIONS_FILE = "equations.txt"
equations = ["x * y", "x**2 + y", "x**2 + y**2", "x**3 + y**3", "sin(x) + y", "exp(x**2 + y**2)"]


# Функции работы с файлом уравнений
def load_equations():
    # Загрузка уравнений из файла
    global equations
    try:
        with open(EQUATIONS_FILE, 'r', encoding='utf-8') as f:
            loaded = [line.strip() for line in f if line.strip()]
            if loaded:
                equations = loaded
    except FileNotFoundError:
        save_all_equations()
    except Exception as e:
        print(f"Ошибка загрузки уравнений: {e}")


def save_all_equations():
    # Сохранение предустановленных уравнений
    with open(EQUATIONS_FILE, 'w', encoding='utf-8') as f:
        for eq in equations:
            f.write(eq + '\n')


def save_equation_to_file(equation):
    # Сохранение пользовательских уравнений
    if equation not in equations:
        equations.append(equation)
        save_all_equations()
        return True
    return False

calculation_errors = {}  # Список ошибок при расчете уравнений

# Словарь разрешенных функций
SAFE_FUNCTIONS = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "exp": math.exp, "log": math.log, "log10": math.log10,
    "sqrt": math.sqrt, "abs": abs, "round": round,
    "floor": math.floor, "ceil": math.ceil,
    "pi": math.pi, "e": math.e
}

# Безопасный eval
def safe_eval(expr, local_vars=None, track_errors=True):
    if local_vars is None:
        local_vars = {}

    # Проверка запрещенных конструкций
    forbidden = ['import', 'exec', 'eval', 'open', 'globals', 'locals', '__import__']
    for word in forbidden:
        if word in expr.lower():
            raise ValueError(f"Запрещённое ключевое слово: {word}")

    # Проверка AST
    try:
        tree = ast.parse(expr, mode='eval')
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                raise ValueError("Доступ к атрибутам запрещён")
            if isinstance(node, ast.Name) and node.id not in SAFE_FUNCTIONS and node.id not in local_vars:
                if node.id not in dir(math):
                    raise ValueError(f"Использование неизвестной переменной: {node.id}")
    except SyntaxError as e:
        raise ValueError(f"Синтаксическая ошибка: {e}")

    # Безопасное окружение
    safe_globals = {}  # Пустой словарь
    safe_globals.update(SAFE_FUNCTIONS)
    safe_globals.update(local_vars)

    try:
        result = eval(expr, safe_globals)

        if isinstance(result, (int, float)):
            if math.isnan(result) or math.isinf(result):
                if track_errors:
                    x = local_vars.get('x', '?')
                    y = local_vars.get('y', '?')
                    calculation_errors[(x, y)] = {
                        "error_type": "Inf/NaN",
                        "expr": expr,
                        "result": str(result)
                    }
                return None
        return result

    except ZeroDivisionError as e:
        if track_errors:
            x = local_vars.get('x', '?')
            y = local_vars.get('y', '?')
            calculation_errors[(x, y)] = {
                "error_type": "ZeroDivisionError",
                "expr": expr,
                "message": str(e)
            }
        return None

    except Exception as e:
        if track_errors:
            x = local_vars.get('x', '?')
            y = local_vars.get('y', '?')
            calculation_errors[(x, y)] = {
                "error_type": type(e).__name__,
                "expr": expr,
                "message": str(e)
            }
        return None


def validate_equation(expr):
    """Проверяет только синтаксическую корректность уравнения"""
    try:
        # Проверяем только синтаксис, не вычисляем значения
        ast.parse(expr, mode='eval')

        # Дополнительная проверка на запрещенные конструкции
        forbidden = ['__', 'import', 'exec', 'eval', 'open', 'globals', 'locals']
        for word in forbidden:
            if word in expr.lower():
                return False, f"Запрещённое ключевое слово: {word}"

        return True, "Уравнение корректно"

    except SyntaxError as e:
        return False, f"Синтаксическая ошибка: {e}"
    except Exception as e:
        return False, f"Ошибка: {e}"


def add_equation():
    new_eq = equation_var.get().strip()

    if not new_eq:
        tk.messagebox.showerror("Ошибка", "Уравнение не может быть пустым")
        return

    is_valid, error_msg = validate_equation(new_eq)
    if not is_valid:
        tk.messagebox.showerror("Ошибка", f"Некорректное уравнение:\n{error_msg}")
        return

    if new_eq in equations:
        tk.messagebox.showinfo("Информация", "Такое уравнение уже есть в списке")
        return

    if save_equation_to_file(new_eq):
        equation_input['values'] = equations
        equation_var.set(new_eq)
        tk.messagebox.showinfo("Успех", f"Уравнение сохранено:\n{new_eq}")


# Загружаем уравнения
load_equations()

# Интерфейс ввода уравнения
equation_frame = tk.Frame(equation_block)
equation_frame.pack(anchor='w', padx=20, pady=(0, 10), fill='x')

equation_var = tk.StringVar(value=equations[0] if equations else "")

equation_input = ttk.Combobox(
    equation_frame,
    values=equations,
    textvariable=equation_var,
    width=35,
    state='normal'
)
equation_input.pack(side='left', fill='x', expand=True)

save_button = ttk.Button(equation_frame, text="💾", width=3, command=add_equation)
save_button.pack(side='right', padx=(5, 0))

tk.Label(
    equation_block,
    text="Введите уравнение и нажмите 💾 для сохранения",
    font=('Arial', 8),
    fg='gray'
).pack(anchor='w', padx=20, pady=(0, 10))

# ==================== 3. Блок ввода данных ====================

axes_block = tk.Frame(main_frame)
axes_block.pack(anchor='w', fill='x')

# Разделитель
ttk.Separator(axes_block, orient='horizontal').pack(fill='x', pady=10)

# Функция создания поля ввода
def make_entry(parent, default, width=8):
    entry = tk.Entry(parent, width=width, validate='key', validatecommand=(validate_cmd, '%P'))
    entry.insert(0, default)

    def on_focus_out(event):
        value = entry.get()
        if ',' in value:
            entry.delete(0, tk.END)
            entry.insert(0, value.replace(',', '.'))

    entry.bind('<FocusOut>', on_focus_out)
    return entry


# Ось X
x_range_frame = tk.Frame(axes_block)
x_range_frame.pack(anchor='w', fill='x', pady=5)

tk.Label(x_range_frame, text="Ось X:").pack(anchor='w', pady=(0, 5))

x_input_frame = tk.Frame(x_range_frame)
x_input_frame.pack(fill='x')

tk.Label(x_input_frame, text="min:").pack(side='left', padx=(0, 5))
x_min_entry = make_entry(x_input_frame, "-10")
x_min_entry.pack(side='left', padx=(0, 15))

tk.Label(x_input_frame, text="max:").pack(side='left', padx=(0, 5))
x_max_entry = make_entry(x_input_frame, "10")
x_max_entry.pack(side='left')

# Ось Y
y_range_frame = tk.Frame(axes_block)
y_range_frame.pack(anchor='w', fill='x', pady=10)

tk.Label(y_range_frame, text="Ось Y:").pack(anchor='w', pady=(0, 5))

y_input_frame = tk.Frame(y_range_frame)
y_input_frame.pack(fill='x')

tk.Label(y_input_frame, text="min:").pack(side='left', padx=(0, 5))
y_min_entry = make_entry(y_input_frame, "-10")
y_min_entry.pack(side='left', padx=(0, 15))

tk.Label(y_input_frame, text="max:").pack(side='left', padx=(0, 5))
y_max_entry = make_entry(y_input_frame, "10")
y_max_entry.pack(side='left')

# Шаг сетки
shag_frame = tk.Frame(axes_block)
shag_frame.pack(anchor='w', fill='x', pady=10)

tk.Label(shag_frame, text="Шаг сетки:").pack(anchor='w', pady=(0, 5))

shag_input_frame = tk.Frame(shag_frame)
shag_input_frame.pack(fill='x')

tk.Label(shag_input_frame, text="по Х:").pack(side='left', padx=(0, 5))
shag_X_entry = make_entry(shag_input_frame, "1")
shag_X_entry.pack(side='left', padx=(0, 15))

tk.Label(shag_input_frame, text="по Y:").pack(side='left', padx=(0, 5))
shag_Y_entry = make_entry(shag_input_frame, "1")
shag_Y_entry.pack(side='left')

# Глубина сетки
glub_frame = tk.Frame(main_frame)
glub_frame.pack(anchor='w', fill='x', pady=10)

tk.Label(glub_frame, text="Глубина сетки:").pack(anchor='w', pady=(0, 5))

glub_input_frame = tk.Frame(glub_frame)
glub_input_frame.pack(fill='x')

glub_value = tk.IntVar(value=1)

glub_scale = tk.Scale(
    glub_input_frame,
    from_=1, to=10,
    orient='horizontal',
    variable=glub_value,
    length=250,
    tickinterval=1,
    resolution=1,
    showvalue=True
)
glub_scale.pack(side='left')


# Функция получения числа
def get_number(entry):
    value = entry.get().replace(',', '.')
    try:
        return float(value)
    except ValueError:
        return 0.0

# ==================== 4. Вспомогательные функции ====================

def toggle_grid_input_mode():
    """Переключает режим ввода сетки"""
    global grid_file_valid

    if grid_from_file_var.get():
        equation_block.pack_forget()
        axes_block.pack_forget()
        file_block.pack(anchor='w', fill='x', pady=10)
        glub_frame.pack_forget()
        glub_frame.pack(anchor='w', fill='x', pady=10)
        grid_file_valid = False
        grid_file_path.set("")
        file_path_label.config(text="Файл не выбран")
        build_button.config(state='disabled')
    else:
        equation_block.pack(anchor='w', fill='x', pady=(0, 10))
        axes_block.pack(anchor='w', fill='x')
        glub_frame.pack_forget()
        glub_frame.pack(anchor='w', fill='x', pady=10)
        file_block.pack_forget()
        grid_file_path.set("")
        grid_file_valid = False
        build_button.config(state='normal')

def toggle_main_section():
    """Сворачивает/разворачивает секцию"""
    if main_visible.get():
        main_frame.pack_forget()
        toggle_main_btn.config(text="▶")
        main_visible.set(False)
    else:
        main_frame.pack(fill='x', pady=(5, 0))
        toggle_main_btn.config(text="▼")
        main_visible.set(True)


#################################
### Секция: Значения изолиний ###
#################################

# Контейнер секции
display_section = ttk.Frame(widget_frame)
display_section.pack(fill='x', padx=10, pady=5)

display_visible = tk.BooleanVar(value=True)

# Заголовок
display_header = ttk.Frame(display_section)
display_header.pack(fill='x')

ttk.Label(display_header, text="Значения изолиний", font=('Arial', 10, 'bold')).pack(side='left')

toggle_display_btn = ttk.Button(display_header, text="▼", width=3, command=lambda: toggle_display_section())
toggle_display_btn.pack(side='right')

# Основной фрейм
display_frame = ttk.LabelFrame(display_section, padding=10)
display_frame.pack(fill='x', pady=(5, 0))

# ===== Режим изолиний =====
auto_iso_var = tk.BooleanVar(value=False)


def toggle_iso_mode():
    if auto_iso_var.get():
        auto_iso_subframe.pack(anchor='w', fill='x', pady=(5, 10))
    else:
        auto_iso_subframe.pack_forget()

# ===== Автоматический режим =====
auto_iso_subframe = tk.Frame(display_frame)

# Тип прогрессии
checkbox_frame = tk.Frame(auto_iso_subframe)
checkbox_frame.pack(anchor='w', fill='x', pady=5)

show_grid_var = tk.BooleanVar(value=False)


def update_checkbox_text():
    if show_grid_var.get():
        show_grid_checkbox.config(text="Геометрическая прогрессия")
    else:
        show_grid_checkbox.config(text="Арифметическая прогрессия")


show_grid_checkbox = tk.Checkbutton(
    checkbox_frame,
    text="Арифметическая прогрессия",
    variable=show_grid_var,
    command=update_checkbox_text
)
show_grid_checkbox.pack(anchor='w', pady=5)

# Количество изолиний
const_prog_frame = tk.Frame(auto_iso_subframe)
const_prog_frame.pack(anchor='w', fill='x', pady=10)

tk.Label(const_prog_frame, text="Количество изолиний:").pack(anchor='w', pady=(0, 5))

const_prog_input_frame = tk.Frame(const_prog_frame)
const_prog_input_frame.pack(fill='x')

const_prog_value = tk.IntVar(value=10)

const_prog_scale = tk.Scale(
    const_prog_input_frame,
    from_=1, to=33,
    orient='horizontal',
    variable=const_prog_value,
    length=250,
    tickinterval=4,
    resolution=1,
    showvalue=True
)
const_prog_scale.pack(side='left')

# ===== Ручной режим =====
manual_iso_subframe = tk.Frame(display_frame)

# Контейнер для списка
manual_isolines_container = tk.Frame(manual_iso_subframe)
manual_isolines_container.pack(fill='x', pady=5)

# Кнопки экспорта/импорта
iso_buttons_frame = tk.Frame(manual_iso_subframe)
iso_buttons_frame.pack(fill='x', pady=(5, 10))


def export_isolines():
    values = get_manual_isolines_values()
    if not values:
        tk.messagebox.showerror("Ошибка", "Нет изолиний для экспорта")
        return
    path = tk.filedialog.asksaveasfilename(
        title="Сохранить изолинии",
        defaultextension=".txt",
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
    )
    if path:
        try:
            with open(path, 'w', encoding='utf-8') as f:
                for value in values:
                    f.write(str(value) + '\n')
            tk.messagebox.showinfo("Успех", f"Изолинии экспортированы в:\n{path}")
        except Exception as e:
            tk.messagebox.showerror("Ошибка", f"Не удалось экспортировать:\n{str(e)}")


def import_isolines():
    path = tk.filedialog.askopenfilename(
        title="Выберите файл с изолиниями",
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
    )
    if not path:
        return
    try:
        with open(path, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f if line.strip()]
        values = []
        for line in lines:
            try:
                parts = line.replace(',', '.').split()
                for part in parts:
                    value = float(part)
                    values.append(value)
            except ValueError:
                continue
        if not values:
            tk.messagebox.showerror("Ошибка", "Файл не содержит корректных чисел")
            return

        # Полное очищение всех строк
        for frame, entry, btn, mode in manual_isolines[:]:
            frame.destroy()
        manual_isolines.clear()

        # Добавление импортированных значений
        for value in values:
            formatted = format_iso_value(str(value))
            if formatted:
                formatted_str, float_value = formatted
                add_manual_iso_line(formatted_str)
                # Блокировка добавленных строк
                if manual_isolines:
                    last_frame, last_entry, last_btn, last_mode = manual_isolines[-1]
                    last_entry.config(state='readonly')
                    if not last_mode.get():
                        last_btn.config(text="− Удалить")
                        last_mode.set(True)

        # Добавление пустой строки
        add_manual_iso_line()

        # На последней пустой строке кнопка должна быть "+ Добавить"
        if manual_isolines:
            last_frame, last_entry, last_btn, last_mode = manual_isolines[-1]
            if last_entry.get().strip() == "":
                last_btn.config(text="+ Добавить")
                last_mode.set(False)

        tk.messagebox.showinfo("Успех", f"Импортировано {len(values)} изолиний")
    except Exception as e:
        tk.messagebox.showerror("Ошибка", f"Не удалось импортировать:\n{str(e)}")


ttk.Button(iso_buttons_frame, text="📤 Экспорт", command=export_isolines).pack(side='left', padx=(0, 10))
ttk.Button(iso_buttons_frame, text="📥 Импорт", command=import_isolines).pack(side='left')



# Список для хранения виджетов
manual_isolines = []
error_label = None


def show_error(message):
    global error_label
    if error_label:
        error_label.destroy()
    error_label = tk.Label(manual_iso_subframe, text=message, fg="red", font=('Arial', 9))
    error_label.pack(anchor='w', pady=(5, 0))
    error_label.after(3000, lambda: error_label.destroy() if error_label else None)


def format_iso_value(value_str):
    if not value_str or value_str == "-":
        return None
    value_str = value_str.replace(',', '.')
    try:
        value = float(value_str)
        formatted = f"{value:g}"
        return formatted, value
    except:
        return None


def add_manual_iso_line(value=""):
    iso_frame = tk.Frame(manual_isolines_container)
    iso_frame.pack(fill='x', pady=2)

    is_delete_mode = tk.BooleanVar(value=False)

    iso_entry = tk.Entry(iso_frame, width=20, validate='key', validatecommand=(validate_cmd, '%P'))
    iso_entry.pack(side='left', padx=(0, 5))
    if value:
        iso_entry.insert(0, value)

    def handle_button_click():
        global error_label
        if is_delete_mode.get():
            iso_frame.destroy()
            manual_isolines.remove((iso_frame, iso_entry, action_btn, is_delete_mode))
            if error_label:
                error_label.destroy()
                error_label = None
        else:
            current_value = iso_entry.get().strip()
            if not current_value:
                show_error("Ошибка: поле не может быть пустым!")
                return
            formatted = format_iso_value(current_value)
            if not formatted:
                show_error("Ошибка: введите корректное число!")
                return
            formatted_str, float_value = formatted
            # Проверка на дублирование
            existing_values = []
            for frame, entry, btn, mode in manual_isolines:
                if entry != iso_entry:
                    value_str = entry.get().strip()
                    if value_str:
                        try:
                            value = float(value_str.replace(',', '.'))
                            existing_values.append(value)
                        except:
                            pass
            if float_value in existing_values:
                show_error(f"Ошибка: значение {formatted_str} уже существует!")
                return
            iso_entry.delete(0, tk.END)
            iso_entry.insert(0, formatted_str)
            iso_entry.config(state='readonly')
            action_btn.config(text="− Удалить")
            is_delete_mode.set(True)
            add_manual_iso_line()
            if error_label:
                error_label.destroy()
                error_label = None

    action_btn = tk.Button(iso_frame, text="+ Добавить", command=handle_button_click)
    action_btn.pack(side='left')
    manual_isolines.append((iso_frame, iso_entry, action_btn, is_delete_mode))


def clear_manual_isolines():
    for frame, entry, btn, mode in manual_isolines:
        frame.destroy()
    manual_isolines.clear()
    add_manual_iso_line()


def get_manual_isolines_values():
    values = []
    for frame, entry, btn, mode in manual_isolines:
        value_str = entry.get().strip()
        if value_str:
            try:
                value = float(value_str.replace(',', '.'))
                values.append(value)
            except:
                pass
    return sorted(values)


# Создаем первую пустую строку
add_manual_iso_line()

# По умолчанию показываем ручной режим
manual_iso_subframe.pack(anchor='w', fill='x', pady=(5, 10))
auto_iso_subframe.pack_forget()

tk.Checkbutton(display_frame, text="Автоматическое создание изолиний", variable=auto_iso_var,
               command=toggle_iso_mode).pack(anchor='w')


# ===== Функция сворачивания =====
def toggle_display_section():
    if display_visible.get():
        display_frame.pack_forget()
        toggle_display_btn.config(text="▶")
        display_visible.set(False)
    else:
        display_frame.pack(fill='x', pady=(5, 0))
        toggle_display_btn.config(text="▼")
        display_visible.set(True)


###############################
### Секция: Координаты мыши ###
###############################

# Контейнер секции
mouse_section = ttk.Frame(widget_frame)
mouse_section.pack(fill='x', padx=10, pady=5)

mouse_coords_visible = tk.BooleanVar(value=False)
snap_to_isolines = tk.BooleanVar(value=False)

# Заголовок
mouse_coords_header = ttk.Frame(mouse_section)
mouse_coords_header.pack(fill='x')

ttk.Label(mouse_coords_header, text="Координаты мыши", font=('Arial', 10, 'bold')).pack(side='left')

toggle_mouse_btn = ttk.Button(mouse_coords_header, text="▶", width=3, command=lambda: toggle_mouse_section())
toggle_mouse_btn.pack(side='right')

# Основной фрейм
mouse_coords_frame = ttk.LabelFrame(mouse_section, padding=10)

# ===== Координаты под курсором =====
coords_display_frame = ttk.Frame(mouse_coords_frame)
coords_display_frame.pack(fill='x', pady=5)

ttk.Label(coords_display_frame, text="X:", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky='w', padx=5)
x_coord_label = ttk.Label(coords_display_frame, text="---", font=('Arial', 9), width=15, relief='sunken')
x_coord_label.grid(row=0, column=1, sticky='w', padx=5)

ttk.Label(coords_display_frame, text="Y:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky='w', padx=5)
y_coord_label = ttk.Label(coords_display_frame, text="---", font=('Arial', 9), width=15, relief='sunken')
y_coord_label.grid(row=1, column=1, sticky='w', padx=5)

ttk.Label(mouse_coords_frame, text="Координаты под курсором мыши",
          font=('Arial', 8), foreground='gray').pack(anchor='w', pady=(5, 0))

# ===== Чекбокс привязки к изолиниям =====
snap_frame = ttk.Frame(mouse_coords_frame)
snap_frame.pack(anchor='w', fill='x', pady=(10, 0))

snap_checkbox = ttk.Checkbutton(
    snap_frame,
    text="Показать ближайшую точку на изолинии",
    variable=snap_to_isolines,
    command=lambda: toggle_snap_subsection()
)
snap_checkbox.pack(anchor='w', pady=5)

# ===== Подсекция ближайшей точки =====
snap_subsection = ttk.LabelFrame(mouse_coords_frame, text="Ближайшая точка на изолинии", padding=5)
snap_coords_frame = ttk.Frame(snap_subsection)
snap_coords_frame.pack(fill='x', pady=5)

# Левый столбец (X, Y)
coord_frame = ttk.Frame(snap_coords_frame)
coord_frame.pack(side='left')

ttk.Label(coord_frame, text="X:", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky='w', padx=3)
snap_x_label = ttk.Label(coord_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
snap_x_label.grid(row=0, column=1, sticky='w', padx=2)

ttk.Label(coord_frame, text="Y:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky='w', padx=3)
snap_y_label = ttk.Label(coord_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
snap_y_label.grid(row=1, column=1, sticky='w', padx=2)

# Правый столбец (Z, Расстояние)
value_frame = ttk.Frame(snap_coords_frame)
value_frame.pack(side='left', padx=(10, 0))

ttk.Label(value_frame, text="Z:", font=('Arial', 9, 'bold'), width=10, anchor='e').grid(row=0, column=0, padx=3)
snap_z_label = ttk.Label(value_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
snap_z_label.grid(row=0, column=1, sticky='w', padx=2)

ttk.Label(value_frame, text="Расстояние:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky='w', padx=3)
snap_dist_label = ttk.Label(value_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
snap_dist_label.grid(row=1, column=1, sticky='w', padx=2)

# ===== Фиксированная точка =====
fixed_frame = ttk.LabelFrame(mouse_coords_frame, text="Фиксированная точка", padding=5)
fixed_coords_frame = ttk.Frame(fixed_frame)
fixed_coords_frame.pack(fill='x', pady=5)

# Левый столбец (X, Y)
fixed_coord_frame = ttk.Frame(fixed_coords_frame)
fixed_coord_frame.pack(side='left')

ttk.Label(fixed_coord_frame, text="X:", font=('Arial', 9, 'bold')).grid(row=0, column=0, sticky='w', padx=3)
fixed_x_label = ttk.Label(fixed_coord_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
fixed_x_label.grid(row=0, column=1, sticky='w', padx=2)

ttk.Label(fixed_coord_frame, text="Y:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky='w', padx=3)
fixed_y_label = ttk.Label(fixed_coord_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
fixed_y_label.grid(row=1, column=1, sticky='w', padx=2)

# Правый столбец (Z, Расстояние)
fixed_value_frame = ttk.Frame(fixed_coords_frame)
fixed_value_frame.pack(side='left', padx=(10, 0))

ttk.Label(fixed_value_frame, text="Z:", font=('Arial', 9, 'bold'), width=10, anchor='e').grid(row=0, column=0, padx=3)
fixed_z_label = ttk.Label(fixed_value_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
fixed_z_label.grid(row=0, column=1, sticky='w', padx=2)

ttk.Label(fixed_value_frame, text="Расстояние:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky='w', padx=3)
fixed_dist_label = ttk.Label(fixed_value_frame, text="---", font=('Arial', 9), width=8, relief='sunken')
fixed_dist_label.grid(row=1, column=1, sticky='w', padx=2)

# ===== Переменные =====
current_snap_line = None
fixed_point = None
fixed_line = None
is_fixed = False
isolines_data = {}  # Будет заполняться из C++


# ========== Функции  =================================
def toggle_snap_subsection():
    if snap_to_isolines.get():
        snap_subsection.pack(fill='x', pady=(10, 0))
    else:
        snap_subsection.pack_forget()
        global current_snap_line
        if current_snap_line is not None:
            current_snap_line.remove()
            current_snap_line = None
            canvas.draw()


def find_nearest_isoline_point(x_data, y_data):
    global isolines_data
    if not isolines_data:
        return None, None, float('inf')

    min_dist = float('inf')
    nearest_point = None
    nearest_z = None

    for z_val, segments in isolines_data.items():
        # z_val может быть числом или строкой, приводим к float
        try:
            z_float = float(z_val)
        except (ValueError, TypeError):
            z_float = 0.0

        for segment in segments:
            # Проверяем формат данных
            if isinstance(segment, dict):
                points = segment.get('points', [])
                if len(points) < 2:
                    continue
                # Проходим по всем сегментам между точками
                for i in range(len(points) - 1):
                    start = points[i]
                    end = points[i + 1]

                    # Принудительно преобразуем в числа
                    x1 = float(start[0])
                    y1 = float(start[1])
                    x2 = float(end[0])
                    y2 = float(end[1])

                    dx = x2 - x1
                    dy = y2 - y1

                    if dx == 0 and dy == 0:
                        dist = np.hypot(x_data - x1, y_data - y1)
                        if dist < min_dist:
                            min_dist = dist
                            nearest_point = (x1, y1)
                            nearest_z = z_float
                        continue

                    t = ((x_data - x1) * dx + (y_data - y1) * dy) / (dx * dx + dy * dy)

                    if t < 0:
                        px, py = x1, y1
                    elif t > 1:
                        px, py = x2, y2
                    else:
                        px = x1 + t * dx
                        py = y1 + t * dy

                    dist = np.hypot(x_data - px, y_data - py)
                    if dist < min_dist:
                        min_dist = dist
                        nearest_point = (px, py)
                        nearest_z = z_float
            else:
                # Если segment это кортеж (start, end) - старый формат
                try:
                    start, end = segment
                    x1 = float(start[0])
                    y1 = float(start[1])
                    x2 = float(end[0])
                    y2 = float(end[1])

                    dx = x2 - x1
                    dy = y2 - y1

                    if dx == 0 and dy == 0:
                        dist = np.hypot(x_data - x1, y_data - y1)
                        if dist < min_dist:
                            min_dist = dist
                            nearest_point = (x1, y1)
                            nearest_z = z_float
                        continue

                    t = ((x_data - x1) * dx + (y_data - y1) * dy) / (dx * dx + dy * dy)

                    if t < 0:
                        px, py = x1, y1
                    elif t > 1:
                        px, py = x2, y2
                    else:
                        px = x1 + t * dx
                        py = y1 + t * dy

                    dist = np.hypot(x_data - px, y_data - py)
                    if dist < min_dist:
                        min_dist = dist
                        nearest_point = (px, py)
                        nearest_z = z_float
                except (ValueError, TypeError, IndexError):
                    continue

    return nearest_point, nearest_z, min_dist


def clear_fixed_point():
    global fixed_point, fixed_line, is_fixed
    fixed_point = None
    is_fixed = False
    clear_fixed_btn.config(state='disabled')

    fixed_x_label.config(text="---")
    fixed_y_label.config(text="---")
    fixed_z_label.config(text="---")
    fixed_dist_label.config(text="---")

    fixed_frame.pack_forget()

    if fixed_line is not None:
        fixed_line.remove()
        fixed_line = None
        canvas.draw()


def fix_current_point():
    global fixed_point, fixed_line, is_fixed

    try:
        x_text = x_coord_label.cget("text")
        y_text = y_coord_label.cget("text")

        if x_text != "---" and y_text != "---":
            x_fixed = float(x_text)
            y_fixed = float(y_text)

            if snap_to_isolines.get():
                nearest_point, nearest_z, min_dist = find_nearest_isoline_point(x_fixed, y_fixed)
                if nearest_point is not None:
                    x_fixed, y_fixed = nearest_point
                    fixed_z_label.config(text=f"{nearest_z:.3f}")
                    fixed_dist_label.config(text=f"{min_dist:.4f}")
                else:
                    fixed_z_label.config(text="---")
                    fixed_dist_label.config(text="---")
            else:
                fixed_z_label.config(text="---")
                fixed_dist_label.config(text="---")

            fixed_x_label.config(text=f"{x_fixed:.3f}")
            fixed_y_label.config(text=f"{y_fixed:.3f}")

            fixed_point = (x_fixed, y_fixed)
            is_fixed = True
            clear_fixed_btn.config(state='normal')
            fixed_frame.pack(fill='x', pady=(10, 0))

            if fixed_line is not None:
                fixed_line.remove()

            fixed_line = \
            ax.plot(x_fixed, y_fixed, marker='+', color='red', markersize=10, markeredgewidth=2, zorder=15)[0]
            canvas.draw()
    except Exception as e:
        print(f"Ошибка фиксации: {e}")


def update_mouse_coords(event):
    global current_snap_line

    try:
        if not mouse_coords_visible.get():
            return

        x_pixel, y_pixel = event.x, event.y
        bbox = ax.get_window_extent()

        if (bbox.x0 <= x_pixel <= bbox.x1) and (bbox.y0 <= y_pixel <= bbox.y1):
            xlim = ax.get_xlim()
            ylim = ax.get_ylim()

            norm_x = (x_pixel - bbox.x0) / (bbox.x1 - bbox.x0)
            norm_y = (y_pixel - bbox.y0) / (bbox.y1 - bbox.y0)
            norm_y = 1.0 - norm_y

            x_data = xlim[0] + norm_x * (xlim[1] - xlim[0])
            y_data = ylim[0] + norm_y * (ylim[1] - ylim[0])

            x_coord_label.config(text=f"{x_data:.3f}")
            y_coord_label.config(text=f"{y_data:.3f}")

            if snap_to_isolines.get():
                nearest_point, nearest_z, min_dist = find_nearest_isoline_point(x_data, y_data)

                if nearest_point is not None:
                    snap_x_label.config(text=f"{nearest_point[0]:.3f}")
                    snap_y_label.config(text=f"{nearest_point[1]:.3f}")
                    snap_z_label.config(text=f"{nearest_z:.3f}")
                    snap_dist_label.config(text=f"{min_dist:.4f}")

                    if current_snap_line is not None:
                        current_snap_line.remove()

                    current_snap_line = ax.plot([x_data, nearest_point[0]],
                                                [y_data, nearest_point[1]],
                                                color='black', linestyle='--', linewidth=1.5, alpha=0.7, zorder=10)[0]
                    canvas.draw()
                else:
                    snap_x_label.config(text="---")
                    snap_y_label.config(text="---")
                    snap_z_label.config(text="---")
                    snap_dist_label.config(text="---")
                    if current_snap_line is not None:
                        current_snap_line.remove()
                        current_snap_line = None
                        canvas.draw()
            else:
                if current_snap_line is not None:
                    current_snap_line.remove()
                    current_snap_line = None
                    canvas.draw()
        else:
            x_coord_label.config(text="---")
            y_coord_label.config(text="---")
            snap_x_label.config(text="---")
            snap_y_label.config(text="---")
            snap_z_label.config(text="---")
            snap_dist_label.config(text="---")
            if current_snap_line is not None:
                current_snap_line.remove()
                current_snap_line = None
                canvas.draw()
    except Exception as e:
        print(f"Ошибка: {e}")


def toggle_mouse_section():
    global current_snap_line
    if mouse_coords_visible.get():
        mouse_coords_frame.pack_forget()
        toggle_mouse_btn.config(text="▶")
        mouse_coords_visible.set(False)
        if current_snap_line is not None:
            current_snap_line.remove()
            current_snap_line = None
            canvas.draw()
        snap_subsection.pack_forget()
        fixed_frame.pack_forget()
    else:
        mouse_coords_frame.pack(fill='x', pady=(5, 0))
        toggle_mouse_btn.config(text="▼")
        mouse_coords_visible.set(True)
        if snap_to_isolines.get():
            snap_subsection.pack(fill='x', pady=(10, 0))
        if is_fixed:
            fixed_frame.pack(fill='x', pady=(10, 0))


# ===== Кнопка очистки =====
clear_fixed_btn = ttk.Button(fixed_frame, text="Очистить фиксацию", command=clear_fixed_point, state='disabled')
clear_fixed_btn.pack(anchor='w', pady=5)

# ===== Привязка событий =====
canvas_widget.bind("<Motion>", update_mouse_coords)
canvas_widget.bind("<Button-3>", lambda event: fix_current_point() if mouse_coords_visible.get() else None)


#################################
### Секция: Настройки отображения ###
#################################

# Контейнер секции
display_settings_section = ttk.Frame(widget_frame)
display_settings_section.pack(fill='x', padx=10, pady=5)

display_settings_visible = tk.BooleanVar(value=False)

# Заголовок
display_settings_header = ttk.Frame(display_settings_section)
display_settings_header.pack(fill='x')

ttk.Label(display_settings_header, text="Настройки отображения", font=('Arial', 10, 'bold')).pack(side='left')

toggle_display_settings_btn = ttk.Button(display_settings_header, text="▶", width=3, command=lambda: toggle_display_settings_section())
toggle_display_settings_btn.pack(side='right')

# Основной фрейм
display_settings_frame = ttk.LabelFrame(display_settings_section, padding=10)

# ===== Цветовая палитра =====
ttk.Label(display_settings_frame, text="Цветовая палитра", font=('Arial', 9, 'bold')).pack(anchor='w', pady=(0, 5))

available_colormaps = ['viridis', 'plasma', 'inferno', 'magma', 'cividis',
                       'coolwarm', 'rainbow', 'jet', 'hot', 'cool', 'spring',
                       'summer', 'autumn', 'winter', 'RdYlBu', 'Spectral',
                       'Set1', 'Set2', 'Set3', 'tab10', 'tab20']

selected_cmap = tk.StringVar(value="rainbow")

ttk.Label(display_settings_frame, text="Выбрать палитру:").pack(anchor='w')
cmap_menu = ttk.OptionMenu(display_settings_frame, selected_cmap, "rainbow", *available_colormaps)
cmap_menu.pack(fill='x', pady=5)

# Превью палитры
ttk.Label(display_settings_frame, text="Превью:", anchor='w').pack(anchor='w', pady=(5, 2))

preview_container = ttk.Frame(display_settings_frame)
preview_container.pack(fill='x', pady=5)

preview_fig = Figure(figsize=(2, 0.5), dpi=80)
preview_ax = preview_fig.add_subplot(111)

gradient = np.linspace(0, 1, 256).reshape(1, -1)
preview_img = preview_ax.imshow(gradient, aspect='auto', cmap=selected_cmap.get())
preview_ax.set_xticks([])
preview_ax.set_yticks([])
preview_ax.set_frame_on(False)

preview_canvas = FigureCanvasTkAgg(preview_fig, master=preview_container)
preview_canvas.draw()
preview_canvas.get_tk_widget().pack(side='left', fill='x', expand=True, padx=5)

# Разделитель
ttk.Separator(display_settings_frame, orient='horizontal').pack(fill='x', pady=10)

# ===== Чекбоксы настроек =====
show_heatmap_var = tk.BooleanVar(value=False)

def update_heatmap():
    create_isoline()

heatmap_checkbox = tk.Checkbutton(
    display_settings_frame,
    text="Режим 'Тепловой карты'",
    variable=show_heatmap_var,
    command=update_heatmap,
    state='disabled'
)
heatmap_checkbox.pack(anchor='w', pady=5)

legend_alpha_var = tk.BooleanVar(value=False)

def toggle_legend_alpha():
    legend = ax.get_legend()
    if legend:
        if legend_alpha_var.get():
            legend.get_frame().set_alpha(0.3)
            for text in legend.get_texts():
                text.set_alpha(0.3)
            for line in legend.get_lines():
                line.set_alpha(0.3)
        else:
            legend.get_frame().set_alpha(1.0)
            for text in legend.get_texts():
                text.set_alpha(1.0)
            for line in legend.get_lines():
                line.set_alpha(1.0)
        canvas.draw()

legend_alpha_checkbox = tk.Checkbutton(
    display_settings_frame,
    text="Прозрачная легенда",
    variable=legend_alpha_var,
    command=toggle_legend_alpha
)
legend_alpha_checkbox.pack(anchor='w', pady=5)

# ===== Функции =====
def get_color_from_palette(index, total):
    if total <= 1:
        position = 0.5
    else:
        position = index / (total - 1)
    cmap = plt.get_cmap(selected_cmap.get())
    return cmap(position)

def update_preview(*args):
    preview_img.set_cmap(selected_cmap.get())
    preview_canvas.draw()
    global redraw_flag
    redraw_flag = True
    create_isoline()

selected_cmap.trace_add('write', update_preview)

def toggle_display_settings_section():
    if display_settings_visible.get():
        display_settings_frame.pack_forget()
        toggle_display_settings_btn.config(text="▶")
        display_settings_visible.set(False)
    else:
        display_settings_frame.pack(fill='x', pady=(5, 0))
        toggle_display_settings_btn.config(text="▼")
        display_settings_visible.set(True)


#################################
### Секция: Сглаживание сплайнов ###
#################################

# Контейнер секции
smoothing_section = ttk.Frame(widget_frame)
smoothing_section.pack(fill='x', padx=10, pady=5)

smoothing_visible = tk.BooleanVar(value=False)

# Заголовок
smoothing_header = ttk.Frame(smoothing_section)
smoothing_header.pack(fill='x')

ttk.Label(smoothing_header, text="Сглаживание", font=('Arial', 10, 'bold')).pack(side='left')

toggle_smoothing_btn = ttk.Button(smoothing_header, text="▶", width=3,
                                  command=lambda: toggle_smoothing_section())
toggle_smoothing_btn.pack(side='right')

# Основной фрейм
smoothing_frame = ttk.LabelFrame(smoothing_section, padding=10)

# ===== Чекбокс использования сплайна =====
use_spline_var = tk.BooleanVar(value=False)


def toggle_spline_input():
    if use_spline_var.get():
        spline_step_frame.pack(anchor='w', fill='x', pady=(10, 0))
    else:
        spline_step_frame.pack_forget()


spline_checkbox = tk.Checkbutton(
    smoothing_frame,
    text="Использовать интерполяционный эрмитов кубический сплайн",
    variable=use_spline_var,
    command=toggle_spline_input
)
spline_checkbox.pack(anchor='w', pady=5)

# ===== Блок шага сплайна (скрыт по умолчанию) =====
spline_step_frame = tk.Frame(smoothing_frame)

tk.Label(spline_step_frame, text="Количество точек на сплайн:", font=('Arial', 9)).pack(anchor='w', pady=(0, 5))

spline_step_input_frame = tk.Frame(spline_step_frame)
spline_step_input_frame.pack(fill='x')

# Переменная для хранения значения
spline_points_count = tk.IntVar(value=100)

# Ползунок от 1 до 501
spline_step_scale = tk.Scale(
    spline_step_input_frame,
    from_=1, to=501,
    orient='horizontal',
    variable=spline_points_count,
    length=250,
    tickinterval=100,
    resolution=1,
    showvalue=True
)
spline_step_scale.pack(side='left')

# ===== Функция сворачивания =====
def toggle_smoothing_section():
    if smoothing_visible.get():
        smoothing_frame.pack_forget()
        toggle_smoothing_btn.config(text="▶")
        smoothing_visible.set(False)
    else:
        smoothing_frame.pack(fill='x', pady=(5, 0))
        toggle_smoothing_btn.config(text="▼")
        smoothing_visible.set(True)


# По умолчанию секция свёрнута
smoothing_frame.pack_forget()


############################################
### Функции для обработки входных данных ###
############################################

def create_point_file():
    """Создает файлы Points.txt и input.txt для C++ программы"""
    try:
        # Очищаем ошибки перед новым расчетом
        calculation_errors.clear()

        # ===== Режим файла =====
        if grid_from_file_var.get():
            if not grid_file_valid or not grid_file_path.get():
                tk.messagebox.showerror("Ошибка", "Пожалуйста, выберите корректный файл сетки")
                return False
        else:
            # Режим уравнения
            if len(equation_var.get().strip()) < 1:
                tk.messagebox.showerror("Ошибка", "Пожалуйста, введите уравнение")
                return False

            # Получаем данные из полей ввода
            x_min = get_number(x_min_entry)
            x_max = get_number(x_max_entry)
            y_min = get_number(y_min_entry)
            y_max = get_number(y_max_entry)
            shag_x = get_number(shag_X_entry)
            shag_y = get_number(shag_Y_entry)
            equation = equation_var.get()

            # Проверка границ
            if x_min > x_max:
                x_min, x_max = x_max, x_min
            if y_min > y_max:
                y_min, y_max = y_max, y_min

            # Генерация координат
            x_coords = np.arange(x_min, x_max + shag_x / 2, shag_x)
            y_coords = np.arange(y_max, y_min - shag_y / 2, -shag_y)

            rows = len(y_coords)
            cols = len(x_coords)

            # Запись Points.txt
            with open('Points.txt', 'w') as p_file:
                p_file.write(f"{rows} {cols}\n")
                for y in y_coords:
                    for x in x_coords:
                        z = safe_eval(equation, {'x': x, 'y': y}, track_errors=True)
                        if z is not None:
                            z = round(z, 5)
                            p_file.write(f"{x} {y} {z}\n")
                        else:
                            p_file.write(f"{x} {y} N\n")

        # ===== Проверка ошибок =====
        if calculation_errors:
            stats = {}
            for error in calculation_errors.values():
                error_type = error.get("error_type", "Unknown")
                stats[error_type] = stats.get(error_type, 0) + 1

            msg = "При вычислениях возникли ошибки:\n\n"
            for err_type, count in stats.items():
                msg += f"  • {err_type}: {count} раз(а)\n"
            msg += f"\nВсего точек с ошибками: {len(calculation_errors)}\n\n"
            msg += "Продолжить построение?"

            if not tk.messagebox.askyesno("Ошибки вычислений", msg, icon='warning'):
                return False

        # Запись input.txt
        grid_depth = glub_value.get()
        auto_mode = "1" if auto_iso_var.get() else "0"

        # Параметры сглаживания
        use_spline = "1" if use_spline_var.get() else "0"
        # Для ползунка используем .get() напрямую, т.к. это IntVar
        spline_step = spline_points_count.get() if use_spline_var.get() else 10

        isolines_param1 = f"-1"
        isolines_values = get_manual_isolines_values()
        if auto_iso_var.get():
            progress_type = "1" if show_grid_var.get() else "0"
            isolines_param1 = f"{progress_type} {const_prog_value.get()}"
        else:
            if not isolines_values:
                tk.messagebox.showerror("Ошибка", "В ручном режиме необходимо добавить хотя бы одну изолинию!")
                return False
        isolines_param2 = " ".join(str(v) for v in isolines_values)

        inp1 = grid_file_path.get() if grid_from_file_var.get() else equation_var.get()

        with open('input.txt', 'w', encoding='cp1251') as file:
            file.write(f"{inp1}\n")
            file.write(f"{grid_depth}\n")
            file.write(f"{auto_mode}\n")
            if isolines_param1 != "-1":
                file.write(f"{isolines_param1}\n")
            file.write(f"{isolines_param2}\n")
            file.write(f"end\n")
            file.write(f"{use_spline}\n")
            file.write(f"{spline_step}\n")

    except ValueError as e:
        tk.messagebox.showerror("Ошибка", f"Неверный формат числа:\n{str(e)}")
        return False
    except Exception as e:
        tk.messagebox.showerror("Ошибка", f"Не удалось создать файл:\n{str(e)}")
        return False

    return True


def run_cpp():
    """Запускает C++ программу для отрисовки изолиний"""
    try:
        result = subprocess.run(['Программа построения линий равного уровня скалярной функции.exe'],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding='utf-8')
        return True
    except FileNotFoundError:
        tk.messagebox.showerror("Ошибка", "Не найден exe файл")
        return False
    except subprocess.CalledProcessError as e:
        tk.messagebox.showerror("Ошибка", f"Ошибка при выполнении программы:\n{e.stderr}")
        return False

##################################
### Функция отрисовки изолиний ###
##################################

def get_grid_bounds():
    """Возвращает границы сетки из Points.txt или из полей ввода"""
    if grid_from_file_var.get():
        try:
            with open(grid_file_path.get(), 'r') as f:
                lines = [l.strip() for l in f if l.strip()]
            if len(lines) >= 2:
                rows, cols = map(int, lines[0].split())
                all_x, all_y = [], []
                for i in range(1, rows * cols + 1):
                    if i < len(lines):
                        parts = lines[i].split()
                        if len(parts) >= 2:
                            all_x.append(float(parts[0]))
                            all_y.append(float(parts[1]))
                return min(all_x), max(all_x), min(all_y), max(all_y)
        except:
            pass

    # По умолчанию из полей ввода
    return (get_number(x_min_entry), get_number(x_max_entry),
            get_number(y_min_entry), get_number(y_max_entry))

def smooth_heatmap_boundaries(Z_grid, isolines_values, iterations=3):
    # Сглаживает границы между зонами влияния изолиний
    Z_grid_smoothed = Z_grid.copy()
    isolines_sorted = sorted(isolines_values)

    # Вычисление границы между зонами (середины между изолиниями)
    boundaries = []
    for i in range(len(isolines_sorted) - 1):
        boundaries.append((isolines_sorted[i] + isolines_sorted[i + 1]) / 2)

    ny, nx = Z_grid.shape

    for _ in range(iterations):
        changed = False
        new_grid = Z_grid_smoothed.copy()

        for i in range(nx):
            for j in range(ny):
                current_val = Z_grid_smoothed[j, i]
                if current_val in isolines_sorted:
                    idx = isolines_sorted.index(current_val)

                    if idx == 0:
                        dist_to_boundary = abs(current_val - boundaries[0])
                    elif idx == len(isolines_sorted) - 1:
                        dist_to_boundary = abs(current_val - boundaries[-1])
                    else:
                        dist_to_boundary = min(abs(current_val - boundaries[idx - 1]),
                                               abs(current_val - boundaries[idx]))

                    if dist_to_boundary < 0.1 * (isolines_sorted[-1] - isolines_sorted[0]) / len(isolines_sorted):
                        neighbors = []
                        for di in [-1, 0, 1]:
                            for dj in [-1, 0, 1]:
                                ni, nj = i + di, j + dj
                                if 0 <= ni < nx and 0 <= nj < ny:
                                    neighbors.append(Z_grid_smoothed[nj, ni])

                        if neighbors:
                            from collections import Counter
                            most_common = Counter(neighbors).most_common(1)[0][0]
                            if most_common != current_val:
                                new_grid[j, i] = most_common
                                changed = True

        Z_grid_smoothed = new_grid
        if not changed:
            break

    return Z_grid_smoothed


# ==================== Функции для работы с окном прогресса ====================

def create_progress_window():
    """Создает и возвращает окно прогресса"""
    progress_window = tk.Toplevel(window)
    progress_window.title("Выполняется расчет")
    progress_window.geometry("400x120")
    progress_window.transient(window)
    progress_window.grab_set()

    # Центровка окна
    progress_window.update_idletasks()
    x = (progress_window.winfo_screenwidth() // 2) - (400 // 2)
    y = (progress_window.winfo_screenheight() // 2) - (120 // 2)
    progress_window.geometry(f"400x120+{x}+{y}")

    tk.Label(progress_window, text="Выполняется расчет изолиний", font=('Arial', 12, 'bold')).pack(pady=10)

    progress_bar = ttk.Progressbar(progress_window, mode='indeterminate', length=300)
    progress_bar.pack(pady=10)
    progress_bar.start(10)

    status_label = tk.Label(progress_window, text="Подготовка данных...", font=('Arial', 9))
    status_label.pack(pady=5)

    progress_window.update()
    return progress_window, progress_bar, status_label


# ==================== Функции для парсинга файла ====================

def parse_splines_file(filepath):
    """Парсит файл со сплайнами и возвращает структуру данных"""
    with open(filepath, 'r') as file:
        data = file.read()

    splines_data = {}
    current_z = None
    current_spline = []
    current_closed = False

    lines_list = data.strip().split('\n')
    for line in lines_list:
        line = line.strip()
        if not line:
            continue

        if line.startswith('z='):
            # Сохраняем предыдущий сплайн
            if current_z is not None and current_spline:
                if current_z not in splines_data:
                    splines_data[current_z] = []
                splines_data[current_z].append({
                    'points': current_spline.copy(),
                    'closed': current_closed
                })
                current_spline = []

            # Сохраняем Z значение
            z_str = line.split('=')[1].strip()
            try:
                current_z = float(z_str)
            except ValueError:
                current_z = z_str
            current_closed = False

        elif line == 'closed':
            if current_z is not None and current_spline:
                if current_z not in splines_data:
                    splines_data[current_z] = []
                splines_data[current_z].append({
                    'points': current_spline.copy(),
                    'closed': True
                })
                current_spline = []
            current_closed = False

        elif line == 'open':
            if current_z is not None and current_spline:
                if current_z not in splines_data:
                    splines_data[current_z] = []
                splines_data[current_z].append({
                    'points': current_spline.copy(),
                    'closed': False
                })
                current_spline = []
            current_closed = False

        else:
            try:
                parts = line.split()
                if len(parts) == 2:
                    x = float(parts[0])
                    y = float(parts[1])
                    current_spline.append((x, y))
            except ValueError:
                pass

    # Сохраняем последний сплайн
    if current_z is not None and current_spline:
        if current_z not in splines_data:
            splines_data[current_z] = []
        splines_data[current_z].append({
            'points': current_spline.copy(),
            'closed': current_closed
        })

    return splines_data


def generate_colors(z_values):
    """Генерирует цвета для каждого уровня Z"""
    colors = {}
    total = len(z_values)
    for i, z in enumerate(z_values):
        colors[z] = get_color_from_palette(i, total)
    return colors


# ==================== Функции для тепловой карты ====================

def build_heatmap(splines_data, x_min, x_max, y_min, y_max, sorted_z, colors):
    """Строит тепловую карту на основе изолиний"""
    nx, ny = 500, 500
    x = np.linspace(x_min, x_max, nx)
    y = np.linspace(y_min, y_max, ny)
    X, Y = np.meshgrid(x, y)

    # Собираем все точки изолиний
    all_points = []
    point_values = []
    point_set = set()

    for z_str, spline_list in splines_data.items():
        z_val = float(z_str)
        for spline_info in spline_list:
            points = spline_info['points']
            for pt in points:
                point_key = (round(pt[0], 8), round(pt[1], 8))
                if point_key not in point_set:
                    point_set.add(point_key)
                    all_points.append([pt[0], pt[1]])
                    point_values.append(z_val)

    if not all_points:
        return None

    all_points = np.array(all_points)
    point_values = np.array(point_values)

    # Поиск ближайших точек
    try:
        from scipy.spatial import cKDTree
        tree = cKDTree(all_points)
        grid_points = np.column_stack([X.ravel(), Y.ravel()])
        distances, indices = tree.query(grid_points, k=1)
        Z_grid = point_values[indices].reshape(X.shape)
    except ImportError:
        Z_grid = np.zeros_like(X)
        grid_points = np.column_stack([X.ravel(), Y.ravel()])
        for idx, (px, py) in enumerate(grid_points):
            dists = np.hypot(px - all_points[:, 0], py - all_points[:, 1])
            min_idx = np.argmin(dists)
            Z_grid.flat[idx] = point_values[min_idx]

    # Создаем RGB массив
    constant_alpha = 0.5
    rgb_array = np.zeros((ny, nx, 3))

    for i, z_val in enumerate(sorted_z):
        mask = np.isclose(Z_grid, float(z_val), rtol=1e-5, atol=1e-5)
        color = colors[z_val]
        for c in range(3):
            rgb_array[:, :, c][mask] = color[c]

    rgba_array = np.dstack([rgb_array, np.full((ny, nx), constant_alpha)])

    return rgba_array, [x_min, x_max, y_min, y_max]


def draw_splines(splines_data, sorted_z, colors):
    """Отрисовывает сплайны на графике"""
    for z_str in sorted_z:
        color = colors[z_str]
        for spline_info in splines_data[z_str]:
            points = spline_info['points']
            is_closed = spline_info['closed']

            if len(points) >= 2:
                xs = [p[0] for p in points]
                ys = [p[1] for p in points]
                ax.plot(xs, ys, color=color, linewidth=2.5, zorder=5)

                if is_closed and len(points) > 2:
                    ax.plot([points[-1][0], points[0][0]],
                            [points[-1][1], points[0][1]],
                            color=color, linewidth=2.5, zorder=5)

        # Добавляем легенду
        ax.plot([], [], label=f'z = {z_str}', color=color, linewidth=2.5)


def draw_frame_borders(x_min, x_max, y_min, y_max):
    """Отрисовывает рамку графика"""
    ax.plot([x_min, x_max], [y_min, y_min], color='black', linewidth=2, zorder=3)
    ax.plot([x_min, x_max], [y_max, y_max], color='black', linewidth=2, zorder=3)
    ax.plot([x_min, x_min], [y_min, y_max], color='black', linewidth=2, zorder=3)
    ax.plot([x_max, x_max], [y_min, y_max], color='black', linewidth=2, zorder=3)


def setup_legend():
    """Настраивает легенду графика"""
    if not ax.get_legend_handles_labels()[0]:
        return

    legend = ax.legend(loc='upper right', facecolor='white', edgecolor='black')
    alpha = 0.3 if legend_alpha_var.get() else 1.0
    legend.get_frame().set_alpha(alpha)
    for text in legend.get_texts():
        text.set_alpha(alpha)
    for line in legend.get_lines():
        line.set_alpha(alpha)


# ==================== Функции для панорамирования и зума ====================

def setup_pan_and_zoom():
    """Настраивает обработчики для панорамирования и зума"""
    is_panning = False
    last_x, last_y = 0, 0
    zoom_factor = 1.1

    def start_pan(event):
        nonlocal is_panning, last_x, last_y
        is_panning = True
        last_x = event.x
        last_y = event.y

    def pan_with_mouse(event):
        nonlocal is_panning, last_x, last_y
        if not is_panning:
            return
        dx = event.x - last_x
        dy = event.y - last_y
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        x_range = xlim[1] - xlim[0]
        y_range = ylim[1] - ylim[0]
        sensitivity = 0.001
        ax.set_xlim(xlim[0] - dx * x_range * sensitivity,
                    xlim[1] - dx * x_range * sensitivity)
        ax.set_ylim(ylim[0] + dy * y_range * sensitivity,
                    ylim[1] + dy * y_range * sensitivity)
        last_x = event.x
        last_y = event.y
        canvas.draw()

    def stop_pan(event):
        nonlocal is_panning
        is_panning = False

    def zoom_with_mouse(event):
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        inv = ax.transData.inverted()
        x_data, y_data = inv.transform((event.x, event.y))

        scale_factor = 1 / zoom_factor if event.delta > 0 else zoom_factor

        new_xlim = [x_data - (x_data - xlim[0]) * scale_factor,
                    x_data + (xlim[1] - x_data) * scale_factor]
        new_ylim = [y_data - (y_data - ylim[0]) * scale_factor,
                    y_data + (ylim[1] - y_data) * scale_factor]
        ax.set_xlim(*new_xlim)
        ax.set_ylim(*new_ylim)
        canvas.draw()

    canvas_widget.bind("<ButtonPress-1>", start_pan)
    canvas_widget.bind("<B1-Motion>", pan_with_mouse)
    canvas_widget.bind("<ButtonRelease-1>", stop_pan)
    canvas_widget.bind("<MouseWheel>", zoom_with_mouse)


# ==================== Основная функция ====================

def create_isoline():
    """Основная функция построения изолиний"""
    global canvas_widget, isolines_data, redraw_flag

    progress_window, progress_bar, status_label = create_progress_window()

    def process():
        global isolines_data, redraw_flag, first_draw_completed

        try:
            # Шаг 1: Подготовка данных (только при первом запуске)
            if not redraw_flag:
                status_label.config(text="Создание файлов с данными...")
                progress_window.update()

                if not create_point_file():
                    progress_window.destroy()
                    return

                status_label.config(text="Запуск расчетной программы...")
                progress_window.update()

                if not run_cpp():
                    progress_window.destroy()
                    return

            # Шаг 2: Загрузка и парсинг данных
            status_label.config(text="Загрузка данных...")
            progress_window.update()
            splines_data = parse_splines_file('isoline_splines.txt')

            # Шаг 3: Отрисовка
            status_label.config(text="Отрисовка изолиний...")
            progress_window.update()

            # Очистка графика
            ax.clear()

            # Подготовка данных для отрисовки
            sorted_z = sorted(splines_data.keys(), key=float)
            colors = generate_colors(sorted_z)
            x_min, x_max, y_min, y_max = get_grid_bounds()

            # Тепловая карта
            if show_heatmap_var.get() and len(splines_data) > 0:
                status_label.config(text="Построение тепловой карты...")
                progress_window.update()
                heatmap_result = build_heatmap(splines_data, x_min, x_max, y_min, y_max, sorted_z, colors)
                if heatmap_result:
                    rgba_array, extent = heatmap_result
                    ax.imshow(rgba_array, extent=extent, origin='lower', interpolation='bilinear', zorder=0)

            # Отрисовка сплайнов
            draw_splines(splines_data, sorted_z, colors)

            # Сохраняем данные для обработки мыши
            isolines_data = splines_data

            # Настройка графика
            ax.set_xlim(x_min, x_max)
            ax.set_ylim(y_min, y_max)
            draw_frame_borders(x_min, x_max, y_min, y_max)
            ax.set_title('Линии равного уровня' + (' с заливкой' if show_heatmap_var.get() else ''))
            ax.set_xlabel('X')
            ax.set_ylabel('Y')
            setup_legend()
            ax.grid(True, alpha=0.3)
            fig.subplots_adjust(left=0.05, right=0.95, bottom=0.05, top=0.95)
            canvas.draw()

            # Настройка панорамирования и зума (только при первом запуске)
            if not first_draw_completed:
                setup_pan_and_zoom()

            progress_window.destroy()
            redraw_flag = False

            if not first_draw_completed:
                first_draw_completed = True
                window.after(0, lambda: heatmap_checkbox.config(state='normal'))

        except Exception as e:
            progress_window.destroy()
            ax.clear()
            ax.text(0.5, 0.5, f"Ошибка: {str(e)}",
                    horizontalalignment='center',
                    verticalalignment='center',
                    transform=ax.transAxes,
                    fontsize=12)
            canvas.draw()

    threading.Thread(target=process, daemon=True).start()

def draw_line_on_maps(level_map, distance_map, x0, y0, x1, y1, level_idx, base_dist):
    # Отрисовка линии от курсора до изолинии
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy

    x, y = x0, y0
    dist = base_dist

    while True:
        if 0 <= y < level_map.shape[0] and 0 <= x < level_map.shape[1]:
            if level_map[y, x] == -1 or dist < distance_map[y, x]:
                level_map[y, x] = level_idx
                distance_map[y, x] = dist

        if x == x1 and y == y1:
            break

        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy

        dist = base_dist + max(abs(x - x0), abs(y - y0))

# ===== Фрейм с кнопками =====
buttons_frame = tk.Frame(widget_frame)
buttons_frame.pack(anchor='w', padx=10, pady=(30, 10), fill='x')

build_button = tk.Button(buttons_frame, text="Построить график изолиний", command=create_isoline)
build_button.pack(fill='x', pady=(0, 5))

#########################
### Окно 3d отрисовки ###
#########################


def _3d_button_action():
    global points_3d, grid_from_file_var, grid_file_path

    try:
        # ==================== 1. ПОДГОТОВКА ДАННЫХ ====================

        # Создаем Points.txt
        # Очищаем ошибки перед новым расчетом
        calculation_errors.clear()

        # ===== Режим файла =====
        if grid_from_file_var.get():
            if not grid_file_valid or not grid_file_path.get():
                tk.messagebox.showerror("Ошибка", "Пожалуйста, выберите корректный файл сетки")
                return False
        else:
            # Режим уравнения
            if len(equation_var.get().strip()) < 1:
                tk.messagebox.showerror("Ошибка", "Пожалуйста, введите уравнение")
                return False

            # Получаем данные из полей ввода
            x_min = get_number(x_min_entry)
            x_max = get_number(x_max_entry)
            y_min = get_number(y_min_entry)
            y_max = get_number(y_max_entry)
            shag_x = get_number(shag_X_entry)
            shag_y = get_number(shag_Y_entry)
            equation = equation_var.get()

            # Проверка границ
            if x_min > x_max:
                x_min, x_max = x_max, x_min
            if y_min > y_max:
                y_min, y_max = y_max, y_min

            # Генерация координат
            x_coords = np.arange(x_min, x_max + shag_x / 2, shag_x)
            y_coords = np.arange(y_max, y_min - shag_y / 2, -shag_y)

            rows = len(y_coords)
            cols = len(x_coords)

            # Запись Points.txt
            with open('Points.txt', 'w') as p_file:
                p_file.write(f"{rows} {cols}\n")
                for y in y_coords:
                    for x in x_coords:
                        z = safe_eval(equation, {'x': x, 'y': y}, track_errors=True)
                        if z is not None:
                            z = round(z, 5)
                            p_file.write(f"{x} {y} {z}\n")
                        else:
                            p_file.write(f"{x} {y} N\n")

        # ===== Проверка ошибок =====
        if calculation_errors:
            stats = {}
            for error in calculation_errors.values():
                error_type = error.get("error_type", "Unknown")
                stats[error_type] = stats.get(error_type, 0) + 1

            msg = "При вычислениях возникли ошибки:\n\n"
            for err_type, count in stats.items():
                msg += f"  • {err_type}: {count} раз(а)\n"
            msg += f"\nВсего точек с ошибками: {len(calculation_errors)}\n\n"
            msg += "Продолжить построение?"

            if not tk.messagebox.askyesno("Ошибки вычислений", msg, icon='warning'):
                return False

        # ==================== 2. ЗАГРУЗКА ДАННЫХ ====================

        # Функция для загрузки данных с обработкой 'N' как nan
        def load_points_with_nan(filename):
            """Загружает Points.txt, преобразуя 'N' в nan"""
            with open(filename, 'r') as f:
                lines = f.readlines()

            # Первая строка - размеры
            rows, cols = map(int, lines[0].split())

            x_vals = []
            y_vals = []
            z_vals = []

            for line in lines[1:]:
                parts = line.strip().split()
                if len(parts) == 3:
                    try:
                        x = float(parts[0])
                        y = float(parts[1])
                        # Пробуем преобразовать z, если 'N' - ставим nan
                        if parts[2].upper() == 'N':
                            z = np.nan
                        else:
                            z = float(parts[2])
                        x_vals.append(x)
                        y_vals.append(y)
                        z_vals.append(z)
                    except ValueError:
                        continue

            return np.array(x_vals), np.array(y_vals), np.array(z_vals), rows, cols

        # Загружаем данные
        x, y, z, nx_file, ny_file = load_points_with_nan("Points.txt")

        # Фильтруем nan для вычисления границ (только для валидных точек)
        valid_mask = ~np.isnan(z)
        if np.any(valid_mask):
            x_min, x_max = x[valid_mask].min(), x[valid_mask].max()
            y_min, y_max = y[valid_mask].min(), y[valid_mask].max()
            z_min, z_max = z[valid_mask].min(), z[valid_mask].max()
        else:
            # Если все точки nan
            tk.messagebox.showerror("Ошибка", "Нет валидных точек для построения")
            return False

        # Диапазоны
        x_range = x_max - x_min
        y_range = y_max - y_min
        z_range = z_max - z_min

        # Шаг для смещения плоскости
        x_shag = x_range / 20 if x_range > 0 else 0.1
        y_shag = y_range / 20 if y_range > 0 else 0.1
        z_shag = z_range / 20 if z_range > 0 else 0.1

        # Создаем 2D массивы с учетом nan
        x_unique = np.unique(x)
        y_unique = np.unique(y[::-1])  # переворачиваем для правильного порядка
        nx = len(x_unique)
        ny = len(y_unique)

        # Создаем 2D массивы с nan
        X_grid = np.full((ny, nx), np.nan)
        Y_grid = np.full((ny, nx), np.nan)
        Z_grid = np.full((ny, nx), np.nan)

        # Заполняем сетку
        for xi, x_val in enumerate(x_unique):
            for yi, y_val in enumerate(y_unique):
                # Находим индекс точки
                idx = np.where((x == x_val) & (y == y_val))[0]
                if len(idx) > 0:
                    X_grid[yi, xi] = x_val
                    Y_grid[yi, xi] = y_val
                    Z_grid[yi, xi] = z[idx[0]]

        # Сохраняем оригинальные переменные для совместимости с остальным кодом
        # (если где-то используется X, Y, Z вместо X_grid, Y_grid, Z_grid)
        X = X_grid
        Y = Y_grid
        Z = Z_grid

        # ==================== 3. СОЗДАНИЕ ОКНА ====================

        plot_window = tk.Toplevel()
        plot_window.title("3D Визуализация")
        plot_window.geometry("1600x1000+0+0")
        plot_window.grab_release()
        plot_window.focus_force()

        # Главный фрейм
        main_frame = ttk.Frame(plot_window)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)

        # Фрейм для графика (слева)
        graph_frame = ttk.Frame(main_frame)
        graph_frame.pack(side='left', fill='both', expand=True, padx=(0, 10))

        # ==================== 4. ПРАВАЯ ПАНЕЛЬ С ПРОКРУТКОЙ ====================

        right_container = tk.Frame(main_frame, borderwidth=2)
        right_container.pack(side='right', fill='y', padx=(10, 0))
        right_container.grid_rowconfigure(0, weight=1)
        right_container.grid_columnconfigure(0, weight=1)

        # Canvas и Scrollbar
        widget_canvas = tk.Canvas(right_container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(right_container, orient="vertical", command=widget_canvas.yview)
        widget_canvas.configure(yscrollcommand=scrollbar.set)
        widget_canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        # Фрейм для виджетов
        widget_frame = ttk.LabelFrame(widget_canvas, text="Панель управления", padding=10)
        canvas_window = widget_canvas.create_window((0, 0), window=widget_frame, anchor="nw")

        # Настройка прокрутки
        def configure_scroll_region(event):
            widget_canvas.configure(scrollregion=widget_canvas.bbox("all"))

        def configure_canvas_width(event):
            widget_canvas.itemconfig(canvas_window, width=event.width)

        widget_frame.bind("<Configure>", configure_scroll_region)
        widget_canvas.bind("<Configure>", configure_canvas_width)

        def on_mousewheel(event):
            """Прокрутка только для правой панели 3D окна"""
            # Проверяем, нужно ли скроллить (контент больше высоты canvas)
            bbox = widget_canvas.bbox
            if bbox:
                canvas_height = widget_canvas.winfo_height()
                content_height = bbox[3] - bbox[1]
                if content_height <= canvas_height:
                    return  # Не скроллим, если весь контент помещается

            widget = event.widget
            while widget:
                if widget == plot_window:
                    try:
                        if canvas_widget and event.widget != canvas_widget:
                            widget_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                    except:
                        widget_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                    break
                widget = widget.master

        plot_window.bind_all("<MouseWheel>", on_mousewheel)
        # ==================== 5. СОЗДАНИЕ 3D ГРАФИКА ====================

        fig = Figure(figsize=(8, 6))
        ax = fig.add_subplot(111, projection='3d')
        ax.view_init(elev=45, azim=45)

        # ==================== 6. ПЕРЕМЕННЫЕ СОСТОЯНИЯ ====================

        # Поверхности
        surf_collection = None
        cutting_plane = None
        grid_lines = []
        intersection_segments = []

        # Палитра
        current_cmap_name = "viridis"
        available_colormaps = [
            'viridis', 'plasma', 'inferno', 'magma', 'cividis',
            'Blues', 'Reds', 'Greens', 'Purples', 'Oranges',
            'RdBu', 'coolwarm', 'seismic', 'PiYG', 'PRGn', 'BrBG',
            'twilight', 'hsv', 'hot', 'cool', 'spring', 'summer',
            'autumn', 'winter', 'bone', 'copper'
        ]

        # Плоскость разреза
        plane_point = np.array([0.0, 0.0, 0.0])
        plane_normal = np.array([1.0, 0.0, 0.0])
        plane_color = '#FF0000'

        # Чекбоксы
        cut_var = tk.BooleanVar(value=False)
        hide_plane_var = tk.BooleanVar(value=False)
        hide_polgrid_var = tk.BooleanVar(value=False)
        grid_enabled = tk.BooleanVar(value=True)
        real_proportions_var = tk.BooleanVar(value=False)

        # Прозрачность
        alpha1 = tk.DoubleVar(value=0.75)  # По умолчанию 0.75
        alpha2 = tk.DoubleVar(value=0.75)  # По умолчанию 0.75 (будет использоваться как второй ползунок)

        # Шаг сетки
        grid_step_x = tk.DoubleVar(value=(x_max - x_min) / 4)
        grid_step_y = tk.DoubleVar(value=(y_max - y_min) / 4)
        grid_step_z = tk.DoubleVar(value=(z_max - z_min) / 4)

        # Режим коробки
        box_mode_var = tk.BooleanVar(value=False)
        selected_face_var = tk.StringVar(value="X_min (красный)")  # Выбранная грань
        box_alpha_var = tk.DoubleVar(value=0.5)  # Прозрачность плоскостей коробки
        box_offset_var = tk.DoubleVar(value=0.0)  # Смещение грани

        # Цвета граней
        face_colors = {
            "X_min (красный)": '#FF0000',
            "X_max (оранжевый)": '#FF8C00',
            "Y_min (зеленый)": '#00CC00',
            "Y_max (светло-зеленый)": '#90EE90',
            "Z_min (синий)": '#0000FF',
            "Z_max (голубой)": '#00BFFF'
        }

        # Начальные значения граней
        face_offsets = {
            "X_min (красный)": x_min,
            "X_max (оранжевый)": x_max,
            "Y_min (зеленый)": y_min,
            "Y_max (светло-зеленый)": y_max,
            "Z_min (синий)": z_min,
            "Z_max (голубой)": z_max
        }

        box_offset_var = tk.DoubleVar(value=face_offsets[selected_face_var.get()])
        # Чекбоксы для режима коробки
        hide_box_planes_var = tk.BooleanVar(value=False)  # Скрыть плоскости коробки

        ##########################
        ### Функции 3D графика ###
        ##########################

        # ==================== ОСНОВНАЯ СЕКЦИЯ ====================

        # 1. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
        def point_position_to_plane(point, plane_point, plane_normal):
            """Определяет положение точки относительно плоскости"""
            vector_to_point = point - plane_point
            dot_product = np.dot(vector_to_point, plane_normal)
            return dot_product

        # 2. ФУНКЦИЯ СОЗДАНИЯ ПОВЕРХНОСТИ
        def create_surface_with_polygons():
            """Создает 3D поверхность из полигонов, пропуская полигоны с nan"""
            nonlocal surf_collection, intersection_segments, plane_normal

            # Выбор палитры
            if current_cmap_name in plt.colormaps():
                cmap = plt.colormaps[current_cmap_name]
            else:
                cmap = plt.colormaps['viridis']

            # Нормализация нормали к плоскости (для режима разреза)
            if cut_var.get():
                normal = plane_normal / np.linalg.norm(plane_normal)
            else:
                normal = None

            if box_mode_var.get():
                # Получаем текущие значения смещенных граней
                x_min_box = face_offsets["X_min (красный)"]
                x_max_box = face_offsets["X_max (оранжевый)"]
                y_min_box = face_offsets["Y_min (зеленый)"]
                y_max_box = face_offsets["Y_max (светло-зеленый)"]
                z_min_box = face_offsets["Z_min (синий)"]
                z_max_box = face_offsets["Z_max (голубой)"]

                # Нормали плоскостей коробки (направлены ВНУТРЬ)
                box_normals = {
                    'x_min': np.array([-1, 0, 0]),
                    'x_max': np.array([1, 0, 0]),
                    'y_min': np.array([0, -1, 0]),
                    'y_max': np.array([0, 1, 0]),
                    'z_min': np.array([0, 0, -1]),
                    'z_max': np.array([0, 0, 1])
                }

                # Точки на плоскостях для определения положения
                box_points = {
                    'x_min': np.array([x_min_box, 0, 0]),
                    'x_max': np.array([x_max_box, 0, 0]),
                    'y_min': np.array([0, y_min_box, 0]),
                    'y_max': np.array([0, y_max_box, 0]),
                    'z_min': np.array([0, 0, z_min_box]),
                    'z_max': np.array([0, 0, z_max_box])
                }

            # Массивы для полигонов
            polygons_above = []  # В режиме разреза - выше плоскости / В режиме коробки - ВНУТРИ
            colors_above = []
            polygons_below = []  # В режиме разреза - ниже плоскости / В режиме коробки - СНАРУЖИ
            colors_below = []
            polygons_normal = []
            colors_normal = []

            # Массив для отрезков пересечения
            intersection_segments = []

            # Функция для определения положения точки относительно коробки
            def point_inside_box(point):
                """Возвращает True если точка внутри коробки, False если снаружи"""
                x, y, z = point
                if (x_min_box <= x <= x_max_box and
                        y_min_box <= y <= y_max_box and
                        z_min_box <= z <= z_max_box):
                    return True
                return False

            # Разбиваем квадраты на треугольники
            for i in range(ny - 1):
                for j in range(nx - 1):
                    # Получаем 4 точки квадрата
                    p1 = np.array([X_grid[i, j], Y_grid[i, j], Z_grid[i, j]])
                    p2 = np.array([X_grid[i + 1, j], Y_grid[i + 1, j], Z_grid[i + 1, j]])
                    p3 = np.array([X_grid[i + 1, j + 1], Y_grid[i + 1, j + 1], Z_grid[i + 1, j + 1]])
                    p4 = np.array([X_grid[i, j + 1], Y_grid[i, j + 1], Z_grid[i, j + 1]])

                    # Проверяем на наличие nan в любой из точек
                    if (np.any(np.isnan(p1)) or np.any(np.isnan(p2)) or
                            np.any(np.isnan(p3)) or np.any(np.isnan(p4))):
                        continue

                    triangles = [[p1, p2, p3], [p1, p3, p4]]

                    for triangle in triangles:
                        if np.any(np.isnan(triangle)):
                            continue

                        avg_z = np.mean([p[2] for p in triangle])
                        norm_z = (avg_z - z_min) / (z_max - z_min) if z_max != z_min else 0.5
                        color = cmap(norm_z)

                        # ========== РЕЖИМ РАЗРЕЗА ==========
                        if cut_var.get() and normal is not None:
                            positions = [point_position_to_plane(point, plane_point, normal) for point in triangle]
                            above_count = sum(1 for p in positions if p > 0)
                            below_count = sum(1 for p in positions if p <= 0)

                            if above_count == 3:
                                polygons_above.append(triangle)
                                colors_above.append(color[:3])
                            elif below_count == 3:
                                polygons_below.append(triangle)
                                colors_below.append(color[:3])
                            elif above_count == 2 and below_count == 1:
                                below_idx = positions.index(min(positions))
                                above_indices = [idx for idx in range(3) if idx != below_idx]

                                A = triangle[below_idx]
                                B = triangle[above_indices[0]]
                                C = triangle[above_indices[1]]

                                t1 = positions[below_idx] / (positions[below_idx] - positions[above_indices[0]])
                                t1 = np.clip(t1, 0, 1)
                                P1 = A + t1 * (B - A)

                                t2 = positions[below_idx] / (positions[below_idx] - positions[above_indices[1]])
                                t2 = np.clip(t2, 0, 1)
                                P2 = A + t2 * (C - A)

                                intersection_segments.append((P1.copy(), P2.copy()))

                                triangle_below = [A, P1, P2]
                                polygons_below.append(triangle_below)
                                colors_below.append(color[:3])

                                triangle1_above = [B, C, P2]
                                polygons_above.append(triangle1_above)
                                colors_above.append(color[:3])

                                triangle2_above = [B, P2, P1]
                                polygons_above.append(triangle2_above)
                                colors_above.append(color[:3])

                            elif above_count == 1 and below_count == 2:
                                above_idx = positions.index(max(positions))
                                below_indices = [idx for idx in range(3) if idx != above_idx]

                                A = triangle[above_idx]
                                B = triangle[below_indices[0]]
                                C = triangle[below_indices[1]]

                                t1 = positions[above_idx] / (positions[above_idx] - positions[below_indices[0]])
                                t1 = np.clip(t1, 0, 1)
                                P1 = A + t1 * (B - A)

                                t2 = positions[above_idx] / (positions[above_idx] - positions[below_indices[1]])
                                t2 = np.clip(t2, 0, 1)
                                P2 = A + t2 * (C - A)

                                intersection_segments.append((P1.copy(), P2.copy()))

                                triangle_above = [A, P1, P2]
                                polygons_above.append(triangle_above)
                                colors_above.append(color[:3])

                                triangle1_below = [B, C, P2]
                                polygons_below.append(triangle1_below)
                                colors_below.append(color[:3])

                                triangle2_below = [B, P2, P1]
                                polygons_below.append(triangle2_below)
                                colors_below.append(color[:3])

                            else:
                                avg_pos = np.mean(positions)
                                if avg_pos > 0:
                                    polygons_above.append(triangle)
                                    colors_above.append(color[:3])
                                else:
                                    polygons_below.append(triangle)
                                    colors_below.append(color[:3])

                        # ========== РЕЖИМ КОРОБКИ ==========
                        elif box_mode_var.get():
                            # Функция для отсечения треугольника одной плоскостью с возвратом ОБЕИХ частей
                            def clip_triangle_by_plane(triangle, plane_point, plane_normal):

                                # Вычисляем знаки для каждой вершины
                                signs = [point_position_to_plane(p, plane_point, plane_normal) for p in triangle]

                                inside_count = sum(1 for s in signs if s >= 0)
                                outside_count = 3 - inside_count

                                # Случай 1: все вершины внутри
                                if inside_count == 3:
                                    return [triangle], []

                                # Случай 2: все вершины снаружи
                                if inside_count == 0:
                                    return [], [triangle]

                                # Случай 3: 2 внутри, 1 снаружи
                                if inside_count == 2:
                                    # Находим индекс внешней вершины
                                    outside_idx = [i for i in range(3) if signs[i] < 0][0]
                                    inside_indices = [i for i in range(3) if i != outside_idx]

                                    A = triangle[outside_idx]  # внешняя вершина
                                    B = triangle[inside_indices[0]]  # внутренняя 1
                                    C = triangle[inside_indices[1]]  # внутренняя 2

                                    # Вычисляем точки пересечения на ребрах A-B и A-C
                                    t1 = abs(signs[outside_idx]) / (
                                                abs(signs[outside_idx]) + abs(signs[inside_indices[0]]))
                                    t1 = np.clip(t1, 0, 1)
                                    P1 = A + t1 * (B - A)

                                    t2 = abs(signs[outside_idx]) / (
                                                abs(signs[outside_idx]) + abs(signs[inside_indices[1]]))
                                    t2 = np.clip(t2, 0, 1)
                                    P2 = A + t2 * (C - A)

                                    # Внутренняя часть - четырехугольник B-C-P2-P1, разбиваем на 2 треугольника
                                    inside_poly1 = [B, C, P2]
                                    inside_poly2 = [B, P2, P1]

                                    # Внешняя часть - треугольник A-P1-P2
                                    outside_poly = [A, P1, P2]

                                    return [inside_poly1, inside_poly2], [outside_poly]

                                # Случай 4: 1 внутри, 2 снаружи
                                if inside_count == 1:
                                    # Находим индекс внутренней вершины
                                    inside_idx = [i for i in range(3) if signs[i] >= 0][0]
                                    outside_indices = [i for i in range(3) if i != inside_idx]

                                    A = triangle[inside_idx]  # внутренняя вершина
                                    B = triangle[outside_indices[0]]  # внешняя 1
                                    C = triangle[outside_indices[1]]  # внешняя 2

                                    # Вычисляем точки пересечения на ребрах A-B и A-C
                                    t1 = abs(signs[inside_idx]) / (
                                                abs(signs[inside_idx]) + abs(signs[outside_indices[0]]))
                                    t1 = np.clip(t1, 0, 1)
                                    P1 = A + t1 * (B - A)

                                    t2 = abs(signs[inside_idx]) / (
                                                abs(signs[inside_idx]) + abs(signs[outside_indices[1]]))
                                    t2 = np.clip(t2, 0, 1)
                                    P2 = A + t2 * (C - A)

                                    # Внутренняя часть - треугольник A-P1-P2
                                    inside_poly = [A, P1, P2]

                                    # Внешняя часть - четырехугольник B-C-P2-P1, разбиваем на 2 треугольника
                                    outside_poly1 = [B, C, P2]
                                    outside_poly2 = [B, P2, P1]

                                    return [inside_poly], [outside_poly1, outside_poly2]

                                return [], []

                            # Функция для последовательного отсечения всеми плоскостями коробки
                            def clip_by_box(triangle, box_planes):
                                """
                                Последовательно отсекает треугольник всеми плоскостями коробки
                                Возвращает: (inside_polygons, outside_polygons)
                                """
                                # Начинаем с исходного треугольника как внутреннего кандидата
                                # Наружные части накапливаются отдельно
                                current_inside = [triangle]
                                all_outside = []

                                # Для каждой плоскости отсекаем все текущие внутренние полигоны
                                for plane_point, plane_normal in box_planes:
                                    new_inside = []
                                    for poly in current_inside:
                                        # Отсекаем полигон плоскостью
                                        inside_polys, outside_polys = clip_triangle_by_plane(poly, plane_point,
                                                                                             plane_normal)
                                        new_inside.extend(inside_polys)
                                        all_outside.extend(outside_polys)
                                    current_inside = new_inside
                                    if not current_inside:
                                        break

                                return current_inside, all_outside

                            # Определяем плоскости коробки (нормали направлены ВНУТРЬ)
                            box_planes = [
                                (np.array([x_min_box, 0, 0]), np.array([1, 0, 0])),  # X min (нормаль внутрь: +X)
                                (np.array([x_max_box, 0, 0]), np.array([-1, 0, 0])),  # X max (нормаль внутрь: -X)
                                (np.array([0, y_min_box, 0]), np.array([0, 1, 0])),  # Y min (нормаль внутрь: +Y)
                                (np.array([0, y_max_box, 0]), np.array([0, -1, 0])),  # Y max (нормаль внутрь: -Y)
                                (np.array([0, 0, z_min_box]), np.array([0, 0, 1])),  # Z min (нормаль внутрь: +Z)
                                (np.array([0, 0, z_max_box]), np.array([0, 0, -1]))  # Z max (нормаль внутрь: -Z)
                            ]

                            # Применяем отсечение коробкой
                            inside_polys, outside_polys = clip_by_box(triangle, box_planes)

                            # Добавляем внутренние полигоны (то, что внутри коробки)
                            for poly in inside_polys:
                                if len(poly) >= 3:
                                    # Триангуляция для многоугольников
                                    if len(poly) == 3:
                                        polygons_above.append(poly)
                                        colors_above.append(color[:3])
                                    else:
                                        # Простая триангуляция от первой вершины
                                        center = np.mean(poly, axis=0)
                                        for i in range(len(poly)):
                                            j = (i + 1) % len(poly)
                                            tri = [center, poly[i], poly[j]]
                                            polygons_above.append(tri)
                                            colors_above.append(color[:3])

                            # Добавляем внешние полигоны (то, что снаружи коробки, но было отсечено)
                            for poly in outside_polys:
                                if len(poly) >= 3:
                                    if len(poly) == 3:
                                        polygons_below.append(poly)
                                        colors_below.append(color[:3])
                                    else:
                                        # Триангуляция
                                        center = np.mean(poly, axis=0)
                                        for i in range(len(poly)):
                                            j = (i + 1) % len(poly)
                                            tri = [center, poly[i], poly[j]]
                                            polygons_below.append(tri)
                                            colors_below.append(color[:3])

                        # ========== ОБЫЧНЫЙ РЕЖИМ ==========
                        else:
                            polygons_normal.append(triangle)
                            colors_normal.append(color[:3])

            # Удаление старых коллекций
            if surf_collection is not None:
                for collection in surf_collection:
                    if collection in ax.collections:
                        collection.remove()

            surf_collection = []

            # Создание новых коллекций
            if polygons_normal:
                poly_normal = Poly3DCollection(polygons_normal, facecolors=colors_normal,
                                               alpha=alpha1.get(), linewidths=0.1)
                if hide_polgrid_var.get():
                    edge_colors_normal = [list(color) + [alpha1.get()] for color in colors_normal]
                    poly_normal.set_edgecolor(edge_colors_normal)
                else:
                    poly_normal.set_edgecolor('black')
                surf_collection.append(ax.add_collection3d(poly_normal))

            if polygons_above:
                poly_above = Poly3DCollection(polygons_above, facecolors=colors_above,
                                              alpha=alpha1.get() if not box_mode_var.get() else alpha1.get(),
                                              linewidths=0.1)
                if hide_polgrid_var.get():
                    edge_colors_above = [list(color) + [alpha1.get()] for color in colors_above]
                    poly_above.set_edgecolor(edge_colors_above)
                else:
                    poly_above.set_edgecolor('black')
                surf_collection.append(ax.add_collection3d(poly_above))

            if polygons_below:
                poly_below = Poly3DCollection(polygons_below, facecolors=colors_below,
                                              alpha=alpha2.get() if not box_mode_var.get() else alpha2.get(),
                                              linewidths=0.1)
                if hide_polgrid_var.get():
                    edge_colors_below = [list(color) + [alpha2.get()] for color in colors_below]
                    poly_below.set_edgecolor(edge_colors_below)
                else:
                    poly_below.set_edgecolor('black')
                surf_collection.append(ax.add_collection3d(poly_below))

            # Настройка отображения
            ax.set_xlabel('X')
            ax.set_ylabel('Y')
            ax.set_zlabel('Z')
            ax.axis('off')

            fig.subplots_adjust(left=0, right=1, bottom=-0.5, top=1.5)

            # Масштабирование
            scale_factor = 1.5
            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
            zlim = ax.get_zlim()

            x_center = (xlim[0] + xlim[1]) / 2
            y_center = (ylim[0] + ylim[1]) / 2
            z_center = (zlim[0] + zlim[1]) / 2

            x_range = (xlim[1] - xlim[0]) * scale_factor
            y_range = (ylim[1] - ylim[0]) * scale_factor
            z_range = (zlim[1] - zlim[0]) * scale_factor

            ax.set_xlim(x_center - x_range / 2, x_center + x_range / 2)
            ax.set_ylim(y_center - y_range / 2, y_center + y_range / 2)
            ax.set_zlim(z_center - z_range / 2, z_center + z_range / 2)

            if real_proportions_var.get():
                ax.set_box_aspect([x_range, y_range, z_range])

            fig.canvas.draw_idle()

        # 3. ФУНКЦИЯ СОЗДАНИЯ СЕТКИ
        def create_custom_grid():
            nonlocal grid_lines

            # Удаляем старые линии
            for line in grid_lines:
                try:
                    line.remove()
                except:
                    pass

            if hasattr(ax, 'grid_texts'):
                for text in ax.grid_texts:
                    try:
                        text.remove()
                    except:
                        pass

            grid_lines = []
            ax.grid_texts = []

            if not grid_enabled.get():
                return

            # Получаем текущие углы обзора
            azim = ax.azim % 360
            elev = ax.elev % 360

            # Получаем текущие значения шага
            step_x = grid_step_x.get()
            step_y = grid_step_y.get()
            step_z = grid_step_z.get()

            # Генерируем значения для линий с заданным шагом
            x_vals = np.arange(x_min, x_max + step_x / 2, step_x) if step_x > 0 else np.array([x_min])
            y_vals = np.arange(y_min, y_max + step_y / 2, step_y) if step_y > 0 else np.array([y_min])
            z_vals = np.arange(z_min, z_max + step_z / 2, step_z) if step_z > 0 else np.array([z_min])

            # Параметры
            grid_color = 'gray'
            grid_alpha = 0.9
            grid_linewidth = 1.2
            text_size = 8
            text_bg = dict(facecolor='white', alpha=0.8, edgecolor='none', pad=1)

            # Определяем невидимые грани
            faces_to_draw = []

            # По азимуту определяем невидимые вертикальные грани
            if 0 <= azim < 90:  # вид спереди-справа → невидимы левая и задняя
                faces_to_draw = ['left', 'back']
            elif 90 <= azim < 180:  # вид спереди-слева → невидимы правая и задняя
                faces_to_draw = ['right', 'back']
            elif 180 <= azim < 270:  # вид сзади-слева → невидимы правая и передняя
                faces_to_draw = ['right', 'front']
            else:  # 270-360 вид сзади-справа → невидимы левая и передняя
                faces_to_draw = ['left', 'front']

            # Корректируем в зависимости от высоты
            # При высоте от 90 до 270 (вид снизу) меняем вертикальные грани на противоположные
            if 90 < elev < 270:
                vertical_mapping = {
                    'front': 'back', 'back': 'front',
                    'left': 'right', 'right': 'left'
                }
                faces_to_draw = [vertical_mapping[face] for face in faces_to_draw]

            # Добавляем горизонтальные грани в зависимости от высоты
            if 0 <= elev < 180:  # вид сверху (0-180)
                faces_to_draw.append('bottom')  # невидима нижняя грань
            else:  # вид снизу (180-360)
                faces_to_draw.append('top')  # невидима верхняя грань

            faces_to_draw = list(set(faces_to_draw))

            # Множество для отслеживания уже поставленных подписей
            placed_labels = set()

            # Вспомогательная функция для добавления подписи (без дубликатов)
            def add_label(pos, text_val, color):
                # Округляем позицию для сравнения (избегаем проблем с плавающей точкой)
                key = (round(pos[0], 6), round(pos[1], 6), round(pos[2], 6))
                if key not in placed_labels:
                    try:
                        text = ax.text(pos[0], pos[1], pos[2], f'{text_val:.1f}',
                                       color=color, fontsize=text_size,
                                       ha='center', va='center', bbox=text_bg)
                        ax.grid_texts.append(text)
                        placed_labels.add(key)
                    except:
                        pass

            # ---- РИСУЕМ СЕТКУ И ПОДПИСИ НА НЕВИДИМЫХ ГРАНЯХ ----

            # Верхняя грань (Z = max)
            if 'top' in faces_to_draw:
                for x in x_vals:
                    line = ax.plot([x, x], [y_min, y_max], [z_max, z_max],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)
                for y in y_vals:
                    line = ax.plot([x_min, x_max], [y, y], [z_max, z_max],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)

                # Подписи по 4 сторонам верхней грани
                for x in x_vals[1:-1]:
                    add_label((x, y_min, z_max), x, 'red')  # задняя сторона
                    add_label((x, y_max, z_max), x, 'red')  # передняя сторона

                for y in y_vals[1:-1]:
                    add_label((x_min, y, z_max), y, 'green')  # левая сторона
                    add_label((x_max, y, z_max), y, 'green')  # правая сторона

            # Нижняя грань (Z = min)
            if 'bottom' in faces_to_draw:
                for x in x_vals:
                    line = ax.plot([x, x], [y_min, y_max], [z_min, z_min],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)
                for y in y_vals:
                    line = ax.plot([x_min, x_max], [y, y], [z_min, z_min],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)

                # Подписи по 4 сторонам нижней грани
                for x in x_vals[1:-1]:
                    add_label((x, y_min, z_min), x, 'red')  # задняя сторона
                    add_label((x, y_max, z_min), x, 'red')  # передняя сторона

                for y in y_vals[1:-1]:
                    add_label((x_min, y, z_min), y, 'green')  # левая сторона
                    add_label((x_max, y, z_min), y, 'green')  # правая сторона

            # Передняя грань (Y = max)
            if 'front' in faces_to_draw:
                for x in x_vals:
                    line = ax.plot([x, x], [y_max, y_max], [z_min, z_max],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)
                for z in z_vals:
                    line = ax.plot([x_min, x_max], [y_max, y_max], [z, z],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)

                # Подписи по 4 сторонам передней грани
                for x in x_vals[1:-1]:
                    add_label((x, y_max, z_min), x, 'red')  # нижняя сторона
                    add_label((x, y_max, z_max), x, 'red')  # верхняя сторона

                for z in z_vals[1:-1]:
                    add_label((x_min, y_max, z), z, 'blue')  # левая сторона
                    add_label((x_max, y_max, z), z, 'blue')  # правая сторона

            # Задняя грань (Y = min)
            if 'back' in faces_to_draw:
                for x in x_vals:
                    line = ax.plot([x, x], [y_min, y_min], [z_min, z_max],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)
                for z in z_vals:
                    line = ax.plot([x_min, x_max], [y_min, y_min], [z, z],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)

                # Подписи по 4 сторонам задней грани
                for x in x_vals[1:-1]:
                    add_label((x, y_min, z_min), x, 'red')  # нижняя сторона
                    add_label((x, y_min, z_max), x, 'red')  # верхняя сторона

                for z in z_vals[1:-1]:
                    add_label((x_min, y_min, z), z, 'blue')  # левая сторона
                    add_label((x_max, y_min, z), z, 'blue')  # правая сторона

            # Правая грань (X = max)
            if 'right' in faces_to_draw:
                for y in y_vals:
                    line = ax.plot([x_max, x_max], [y, y], [z_min, z_max],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)
                for z in z_vals:
                    line = ax.plot([x_max, x_max], [y_min, y_max], [z, z],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)

                # Подписи по 4 сторонам правой грани
                for y in y_vals[1:-1]:
                    add_label((x_max, y, z_min), y, 'green')  # нижняя сторона
                    add_label((x_max, y, z_max), y, 'green')  # верхняя сторона

                for z in z_vals[1:-1]:
                    add_label((x_max, y_min, z), z, 'blue')  # задняя сторона
                    add_label((x_max, y_max, z), z, 'blue')  # передняя сторона

            # Левая грань (X = min)
            if 'left' in faces_to_draw:
                for y in y_vals:
                    line = ax.plot([x_min, x_min], [y, y], [z_min, z_max],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)
                for z in z_vals:
                    line = ax.plot([x_min, x_min], [y_min, y_max], [z, z],
                                   color=grid_color, linewidth=grid_linewidth, alpha=grid_alpha)
                    grid_lines.extend(line)

                # Подписи по 4 сторонам левой грани
                for y in y_vals[1:-1]:
                    add_label((x_min, y, z_min), y, 'green')  # нижняя сторона
                    add_label((x_min, y, z_max), y, 'green')  # верхняя сторона

                for z in z_vals[1:-1]:
                    add_label((x_min, y_min, z), z, 'blue')  # задняя сторона
                    add_label((x_min, y_max, z), z, 'blue')  # передняя сторона

        # Функция для обновления сцены после изменения шага сетки
        def update_grid_with_step(event, var):
            validate_positive_focus_out(event, var)
            create_custom_grid()
            update_scene()

        # Функция для выключения сетки
        def toggle_custom_grid():
            create_custom_grid()
            canvas.draw()

        # 4. УПРАВЛЕНИЕ КАМЕРОЙ
        is_rotating = False
        is_panning = False
        last_x, last_y = 0, 0
        zoom_factor = 1.1

        def start_rotate(event):
            nonlocal is_rotating, is_panning, last_x, last_y
            is_rotating = True
            is_panning = False
            last_x = event.x
            last_y = event.y

        def start_pan(event):
            nonlocal is_rotating, is_panning, last_x, last_y
            is_panning = True
            is_rotating = False
            last_x = event.x
            last_y = event.y

        def stop_mouse_action(event):
            nonlocal is_rotating, is_panning
            is_rotating = False
            is_panning = False

        def pan_with_mouse(event):
            nonlocal is_panning, last_x, last_y
            if not is_panning:
                return

            dx = event.x - last_x
            dy = event.y - last_y

            if dx == 0 and dy == 0:
                return

            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
            zlim = ax.get_zlim()

            x_size = xlim[1] - xlim[0]
            y_size = ylim[1] - ylim[0]
            z_size = zlim[1] - zlim[0]

            FRACTION = 0.001

            ones_matrix = np.ones((3, 3))
            ones_matrix[0, 0] = np.sin(np.radians(ax.azim))
            ones_matrix[0, 1] = np.sin(np.radians(ax.elev)) * -np.cos(np.radians(ax.azim))
            ones_matrix[0, 2] = 0
            ones_matrix[1, 0] = -1 * np.cos(np.radians(ax.azim))
            ones_matrix[1, 1] = -1 * np.sin(np.radians(ax.elev)) * np.sin(np.radians(ax.azim))
            ones_matrix[1, 2] = 0
            ones_matrix[2, 0] = 0
            ones_matrix[2, 1] = 1 * np.cos(np.radians(ax.elev))
            ones_matrix[2, 2] = 0

            mouse_motion = np.array([dx, dy, 0])
            world_motion = ones_matrix @ mouse_motion

            if real_proportions_var.get():
                aspect = ax.get_box_aspect()
                world_motion[0] /= aspect[0] / max(aspect)
                world_motion[1] /= aspect[1] / max(aspect)
                world_motion[2] /= aspect[2] / max(aspect)

            delta_x = world_motion[0] * x_size * FRACTION
            delta_y = world_motion[1] * y_size * FRACTION
            delta_z = world_motion[2] * z_size * FRACTION

            ax.set_xlim(xlim[0] + delta_x, xlim[1] + delta_x)
            ax.set_ylim(ylim[0] + delta_y, ylim[1] + delta_y)
            ax.set_zlim(zlim[0] + delta_z, zlim[1] + delta_z)

            last_x = event.x
            last_y = event.y

            if grid_enabled.get():
                create_custom_grid()

            canvas.draw()

        def rotate_with_mouse(event):
            nonlocal is_rotating, last_x, last_y
            if not is_rotating:
                return

            dx = event.x - last_x
            dy = event.y - last_y

            if dx == 0 and dy == 0:
                return

            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
            zlim = ax.get_zlim()

            center_x = (x_min + x_max) / 2
            center_y = (y_min + y_max) / 2
            center_z = (z_min + z_max) / 2

            x_size = xlim[1] - xlim[0]
            y_size = ylim[1] - ylim[0]
            z_size = zlim[1] - zlim[0]

            ax.azim += dx * 0.5
            ax.elev -= dy * 0.5

            ax.set_xlim(center_x - x_size / 2, center_x + x_size / 2)
            ax.set_ylim(center_y - y_size / 2, center_y + y_size / 2)
            ax.set_zlim(center_z - z_size / 2, center_z + z_size / 2)

            if real_proportions_var.get():
                ax.set_box_aspect([x_max - x_min, y_max - y_min, z_max - z_min])

            if grid_enabled.get():
                create_custom_grid()

            last_x = event.x
            last_y = event.y
            canvas.draw()

        def zoom_with_mouse(event):
            if event.delta > 0:
                scale_factor = 1 / zoom_factor
            else:
                scale_factor = zoom_factor

            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
            zlim = ax.get_zlim()

            x_center = (xlim[0] + xlim[1]) / 2
            y_center = (ylim[0] + ylim[1]) / 2
            z_center = (zlim[0] + zlim[1]) / 2

            x_range = (xlim[1] - xlim[0]) * scale_factor
            y_range = (ylim[1] - ylim[0]) * scale_factor
            z_range = (zlim[1] - zlim[0]) * scale_factor

            ax.set_xlim(x_center - x_range / 2, x_center + x_range / 2)
            ax.set_ylim(y_center - y_range / 2, y_center + y_range / 2)
            ax.set_zlim(z_center - z_range / 2, z_center + z_range / 2)

            if real_proportions_var.get():
                new_xlim = ax.get_xlim()
                new_ylim = ax.get_ylim()
                new_zlim = ax.get_zlim()
                x_range_new = new_xlim[1] - new_xlim[0]
                y_range_new = new_ylim[1] - new_ylim[0]
                z_range_new = new_zlim[1] - new_zlim[0]
                ax.set_box_aspect([x_range_new, y_range_new, z_range_new])

            if grid_enabled.get():
                create_custom_grid()

            canvas.draw()

        def reset_view():
            ax.view_init(elev=45, azim=45)
            ax.set_xlim(x_min, x_max)
            ax.set_ylim(y_min, y_max)
            ax.set_zlim(z_min, z_max)

            scale_factor = 1.5
            xlim = ax.get_xlim()
            ylim = ax.get_ylim()
            zlim = ax.get_zlim()

            x_center = (xlim[0] + xlim[1]) / 2
            y_center = (ylim[0] + ylim[1]) / 2
            z_center = (zlim[0] + zlim[1]) / 2

            x_range = (xlim[1] - xlim[0]) * scale_factor
            y_range = (ylim[1] - ylim[0]) * scale_factor
            z_range = (zlim[1] - zlim[0]) * scale_factor

            ax.set_xlim(x_center - x_range / 2, x_center + x_range / 2)
            ax.set_ylim(y_center - y_range / 2, y_center + y_range / 2)
            ax.set_zlim(z_center - z_range / 2, z_center + z_range / 2)

            if real_proportions_var.get():
                ax.set_box_aspect([x_range, y_range, z_range])

            if grid_enabled.get():
                create_custom_grid()

            canvas.draw()

        def set_camera_view(elev, azim):
            ax.view_init(elev=elev, azim=azim)
            canvas.draw()

        # ================= МИНИ-ССЕКЦИЯ =======================

        def toggle_polgrid():
            update_scene()
            canvas.draw()

        def toggle_real_proportions():
            """Включение/выключение реальных пропорций фигуры"""
            if real_proportions_var.get():
                # Реальные пропорции на основе диапазонов данных
                ax.set_box_aspect([x_range, y_range, z_range])
            else:
                # Автоматические пропорции (по умолчанию)
                ax.set_box_aspect([1, 1, 1])  # или None для автоматических

            canvas.draw()

        # ==================== СЕКЦИЯ: ПЛОСКОСТЬ РАЗРЕЗА ====================

        # ===== 1. ОСНОВНЫЕ ФУНКЦИИ ПЛОСКОСТИ =====

        def create_cutting_plane():
            # Функция создания плоскости разреза
            nonlocal cutting_plane
            remove_cutting_plane()
            normal = plane_normal / np.linalg.norm(plane_normal)

            # Создание базовых векторов для проецирования точек на плоскость
            if not np.allclose(np.abs(normal), [0, 0, 1], atol=1e-3):
                basis1 = np.cross(normal, [0, 0, 1])  # Базисный вектор 1 (ортогональный нормали)
            else:
                basis1 = np.cross(normal, [0, 1, 0])  # Альтернативный базис для нормали, параллельной Z
            basis1 = basis1 / np.linalg.norm(basis1)
            basis1 = -basis1

            basis2 = np.cross(normal, basis1)  # Базисный вектор 2 (ортогональный нормали и basis1)
            basis2 = basis2 / np.linalg.norm(basis2)

            # Ребра bounding box (все 12 ребер куба)
            edges = [
                [[x_min, y_min, z_min], [x_max, y_min, z_min]],
                [[x_min, y_max, z_min], [x_max, y_max, z_min]],
                [[x_min, y_min, z_max], [x_max, y_min, z_max]],
                [[x_min, y_max, z_max], [x_max, y_max, z_max]],
                [[x_min, y_min, z_min], [x_min, y_max, z_min]],
                [[x_max, y_min, z_min], [x_max, y_max, z_min]],
                [[x_min, y_min, z_max], [x_min, y_max, z_max]],
                [[x_max, y_min, z_max], [x_max, y_max, z_max]],
                [[x_min, y_min, z_min], [x_min, y_min, z_max]],
                [[x_max, y_min, z_min], [x_max, y_min, z_max]],
                [[x_min, y_max, z_min], [x_min, y_max, z_max]],
                [[x_max, y_max, z_min], [x_max, y_max, z_max]]
            ]

            def line_plane_intersection(p1, p2):
                """Находит точку пересечения отрезка p1-p2 с плоскостью"""
                p1, p2 = np.array(p1), np.array(p2)
                line_dir = p2 - p1
                if np.dot(line_dir, normal) == 0:  # Отрезок параллелен плоскости
                    return None
                t = np.dot(plane_point - p1, normal) / np.dot(line_dir, normal)
                if t < 0 or t > 1:  # Пересечение за пределами отрезка
                    return None
                return p1 + t * line_dir

            # Сохранение точек пересечения плоскости с ребрами куба
            intersection_points = []
            for edge in edges:
                inter = line_plane_intersection(edge[0], edge[1])
                if inter is not None:
                    intersection_points.append(inter)

            # Если найдено хотя бы 3 точки, строится плоскость
            if len(intersection_points) >= 3:
                points = np.array(intersection_points)
                # Проецируем точки на плоскость (переход в 2D координаты)
                plane_coords = []
                for point in points:
                    vec = point - plane_point
                    plane_coords.append([np.dot(vec, basis1), np.dot(vec, basis2)])
                plane_coords = np.array(plane_coords)

                # построение выпуклой оболочки
                from scipy.spatial import ConvexHull
                hull = ConvexHull(plane_coords)
                hull_vertices = points[hull.vertices]  # Вершины в 3D
                vertices_for_poly = np.vstack([hull_vertices, hull_vertices[0]])  # Замыкаем полигон

                plane_alpha = 0.0 if hide_plane_var.get() else 0.5
                plane_poly = Poly3DCollection([vertices_for_poly],
                                              facecolors=plane_color,
                                              alpha=plane_alpha,
                                              linewidths=0,
                                              edgecolors=plane_color)
                cutting_plane = ax.add_collection3d(plane_poly)
            else:
                cutting_plane = None

            update_plane_display()
            canvas.draw()

        def remove_cutting_plane():
            # Удаляет плоскость разреза из графика
            nonlocal cutting_plane
            if cutting_plane is not None:
                try:
                    cutting_plane.remove()
                except:
                    pass
                cutting_plane = None

        def update_scene(event=None):
            # Полное обновление сцены
            try:
                # Сохраняем текущие границы
                current_xlim = ax.get_xlim()
                current_ylim = ax.get_ylim()
                current_zlim = ax.get_zlim()

                # Перестраиваем поверхность
                create_surface_with_polygons()

                # Если включен разрез, создаем плоскость
                if cut_var.get():
                    create_cutting_plane()
                else:
                    remove_cutting_plane()

                # Восстанавливаем границы, если они не изменились
                if ax.get_xlim() != current_xlim:
                    ax.set_xlim(current_xlim)
                if ax.get_ylim() != current_ylim:
                    ax.set_ylim(current_ylim)
                if ax.get_zlim() != current_zlim:
                    ax.set_zlim(current_zlim)

                # Обновляем сетку
                if grid_enabled.get():
                    create_custom_grid()

                # Перерисовываем
                canvas.draw_idle()  # Используем draw_idle вместо draw для асинхронной перерисовки

            except Exception as e:
                print(f"Ошибка обновления сцены: {e}")

        def on_cut_checkbox_changed():
            """
            Обработчик включения/выключения режима разреза
            """
            if cut_var.get():
                # Блокируем режим коробки
                box_mode_checkbox.config(state='disabled')

                # Если режим коробки был включен - выключаем его
                if box_mode_var.get():
                    box_mode_var.set(False)
                    update_box_ui()

                # Устанавливаем прозрачность для режима разреза
                alpha1.set(0.25)  # За плоскостью
                alpha2.set(0.75)  # Перед плоскостью

                # Показываем элементы управления плоскостью
                for widget in plane_control_widgets:
                    widget.pack(fill='x', pady=5)

                # Обновляем UI прозрачности
                update_alpha_ui()

                # Создаем плоскость
                create_cutting_plane()
                update_scene()
            else:
                # Разблокируем режим коробки
                box_mode_checkbox.config(state='normal')

                # Возвращаем стандартную прозрачность
                alpha1.set(0.75)
                alpha2.set(0.75)

                # Скрываем элементы управления плоскостью
                for widget in plane_control_widgets:
                    widget.pack_forget()

                # Обновляем UI прозрачности
                update_alpha_ui()

                # Удаляем плоскость
                remove_cutting_plane()
                hide_plane_var.set(False)
                update_scene()

        def on_hide_plane_changed():
            """Обработчик скрытия/показа плоскости (делает плоскость невидимой, но разрез остается)"""
            if cut_var.get():
                create_cutting_plane()
                canvas.draw()

        def update_plane_display():
            """Обновляет текстовые метки с информацией о точке и нормали плоскости"""
            point_label.config(text=f"Точка: ({plane_point[0]:.1f}, {plane_point[1]:.1f}, {plane_point[2]:.1f})")
            normal_label.config(text=f"Нормаль: ({plane_normal[0]:.3f}, {plane_normal[1]:.3f}, {plane_normal[2]:.3f})")

        def choose_plane_color():
            """Открывает диалог выбора цвета плоскости и обновляет отображение"""
            nonlocal plane_color
            color_code = colorchooser.askcolor(title="Выберите цвет плоскости", initialcolor=plane_color,
                                               parent=plot_window)
            if color_code[1]:
                plane_color = color_code[1]
                color_button.config(bg=plane_color)
                if cut_var.get():
                    update_scene()
            canvas.draw()

        def reset_plane():
            """
            Сбрасывает все параметры плоскости к исходным значениям:
            - Точка в начало координат
            - Нормаль к оси Z (плоскость XY)
            - Угол поворота 15 градусов
            - Единицы измерения - градусы
            """
            nonlocal plane_point, plane_normal
            plane_point[:] = [0.0, 0.0, 0.0]
            plane_normal[:] = [0.0, 0.0, 1.0]
            hide_plane_var.set(False)
            selected_plane_var.set("XY")

            default_angle = 15.0
            if use_radians_var.get():
                rotation_angle_var.set(np.radians(default_angle))
                angle_entry_var.set(f"{np.radians(default_angle):.4f}")
            else:
                rotation_angle_var.set(default_angle)
                angle_entry_var.set(f"{default_angle:.4f}")

            if use_radians_var.get():
                use_radians_var.set(False)
                angle_units_label.config(text="град")

            # Разблокируем кнопки вращения
            btn_x_cw.config(state='normal')
            btn_x_ccw.config(state='normal')
            btn_y_cw.config(state='normal')
            btn_y_ccw.config(state='normal')

            lock_status_label.config(text="Обе оси доступны", foreground="green")
            update_angles_display()

            # Сбрасываем поля ввода координат точки
            point_x_entry.delete(0, tk.END)
            point_y_entry.delete(0, tk.END)
            point_z_entry.delete(0, tk.END)
            point_x_entry.insert(0, "0.0")
            point_y_entry.insert(0, "0.0")
            point_z_entry.insert(0, "0.0")

            if cut_var.get():
                update_scene()

        def move_point(axis, direction):
            """
            Смещает точку плоскости по указанной оси
            axis: 'x', 'y' или 'z'
            direction: 'plus' (вперед) или 'minus' (назад)
            Шаг смещения равен 1/20 от диапазона соответствующей оси
            """
            step = {'x': x_shag, 'y': y_shag, 'z': z_shag}[axis]
            delta = step if direction == 'plus' else -step
            axis_idx = {'x': 0, 'y': 1, 'z': 2}[axis]
            plane_point[axis_idx] += delta

            entries = {'x': point_x_entry, 'y': point_y_entry, 'z': point_z_entry}
            entries[axis].delete(0, tk.END)
            entries[axis].insert(0, f"{plane_point[axis_idx]:.1f}")

            if cut_var.get():
                update_scene()

        def update_point_value(axis):
            """Обновляет координату точки плоскости из соответствующего поля ввода"""
            entries = {'x': point_x_entry, 'y': point_y_entry, 'z': point_z_entry}
            axis_idx = {'x': 0, 'y': 1, 'z': 2}[axis]
            entry = entries[axis]

            try:
                value = float(entry.get().replace(',', '.'))
                plane_point[axis_idx] = value
                entry.delete(0, tk.END)
                entry.insert(0, f"{value:.4f}")
                if cut_var.get():
                    update_scene()
            except (ValueError, tk.TclError):
                # Восстанавливаем предыдущее значение из plane_point
                old_value = plane_point[axis_idx]
                entry.delete(0, tk.END)
                entry.insert(0, f"{old_value:.4f}")

        def get_plane_bounds():
            """
            Вычисляет границы рассекающей плоскости
            Возвращает словарь с информацией:
            - вершины в 2D и 3D
            - ширину, высоту и площадь
            - центр плоскости
            - базисные векторы
            Используется для отображения окна с графиком плоскости
            """
            if not cut_var.get():
                return None

            normal = plane_normal / np.linalg.norm(plane_normal)

            # Создаем базисные векторы плоскости
            if not np.allclose(np.abs(normal), [0, 0, 1], atol=1e-3):
                basis1 = np.cross(normal, [0, 0, 1])
            else:
                basis1 = np.cross(normal, [0, 1, 0])
            basis1 = basis1 / np.linalg.norm(basis1)
            basis1 = -basis1

            basis2 = np.cross(normal, basis1)
            basis2 = basis2 / np.linalg.norm(basis2)

            # Ребра bounding box
            edges = [
                [[x_min, y_min, z_min], [x_max, y_min, z_min]],
                [[x_min, y_max, z_min], [x_max, y_max, z_min]],
                [[x_min, y_min, z_max], [x_max, y_min, z_max]],
                [[x_min, y_max, z_max], [x_max, y_max, z_max]],
                [[x_min, y_min, z_min], [x_min, y_max, z_min]],
                [[x_max, y_min, z_min], [x_max, y_max, z_min]],
                [[x_min, y_min, z_max], [x_min, y_max, z_max]],
                [[x_max, y_min, z_max], [x_max, y_max, z_max]],
                [[x_min, y_min, z_min], [x_min, y_min, z_max]],
                [[x_max, y_min, z_min], [x_max, y_min, z_max]],
                [[x_min, y_max, z_min], [x_min, y_max, z_max]],
                [[x_max, y_max, z_min], [x_max, y_max, z_max]]
            ]

            def line_plane_intersection(p1, p2):
                """Находит пересечение отрезка с плоскостью"""
                p1, p2 = np.array(p1), np.array(p2)
                line_dir = p2 - p1
                if np.dot(line_dir, normal) == 0:
                    return None
                t = np.dot(plane_point - p1, normal) / np.dot(line_dir, normal)
                if t < 0 or t > 1:
                    return None
                return p1 + t * line_dir

            # Собираем точки пересечения
            intersection_points = []
            for edge in edges:
                inter = line_plane_intersection(edge[0], edge[1])
                if inter is not None:
                    intersection_points.append(inter)

            if len(intersection_points) < 3:
                return None

            points = np.array(intersection_points)
            # Проецируем на плоскость
            plane_coords = []
            for point in points:
                vec = point - plane_point
                plane_coords.append([np.dot(vec, basis1), np.dot(vec, basis2)])
            plane_coords = np.array(plane_coords)

            # Строим выпуклую оболочку
            from scipy.spatial import ConvexHull
            hull = ConvexHull(plane_coords)

            hull_vertices_3d = points[hull.vertices]
            hull_vertices_2d = plane_coords[hull.vertices]

            u_coords = hull_vertices_2d[:, 0]
            v_coords = hull_vertices_2d[:, 1]

            width = np.max(u_coords) - np.min(u_coords)
            height = np.max(v_coords) - np.min(v_coords)
            area = width * height

            center_u = (np.max(u_coords) + np.min(u_coords)) / 2
            center_v = (np.max(v_coords) + np.min(v_coords)) / 2
            center_3d = plane_point + center_u * basis1 + center_v * basis2

            return {
                'vertices_2d': hull_vertices_2d,
                'vertices_3d': hull_vertices_3d,
                'width': width,
                'height': height,
                'area': area,
                'center_2d': (center_u, center_v),
                'center_3d': center_3d,
                'basis1': basis1,
                'basis2': basis2
            }

        # ===== 2. ФУНКЦИИ ВРАЩЕНИЯ НОРМАЛИ =====

        def rotate_vector_around_axis(vector, axis, angle_degrees):
            """
            Вращает вектор вокруг заданной оси (формула Родригеса)
            Используется для поворота нормали плоскости
            """
            if np.allclose(vector, 0) or np.allclose(axis, 0):
                return vector.copy()

            axis = np.array(axis, dtype=float)
            axis_norm = np.linalg.norm(axis)
            if axis_norm < 1e-10:
                return vector.copy()
            axis = axis / axis_norm

            angle_rad = np.radians(angle_degrees)
            v = np.array(vector, dtype=float)
            k = axis

            return (v * np.cos(angle_rad) +
                    np.cross(k, v) * np.sin(angle_rad) +
                    k * np.dot(k, v) * (1 - np.cos(angle_rad)))

        def get_angle_in_degrees():
            """Возвращает текущий угол поворота в градусах (с учетом выбранных единиц)"""
            angle = rotation_angle_var.get()
            return np.degrees(angle) if use_radians_var.get() else angle

        def is_normal_baseline(plane):
            """
            Проверяет, является ли текущая нормаль базовой для выбранной плоскости
            Базовая нормаль: для XY = (0,0,1), для XZ = (0,1,0), для YZ = (1,0,0)
            """
            norm = np.linalg.norm(plane_normal)
            if norm < 1e-10:
                return False
            n = np.round(plane_normal / norm, 5)

            if plane == 'XY':
                return np.allclose(np.abs(n), [0, 0, 1], atol=1e-3)
            elif plane == 'XZ':
                return np.allclose(np.abs(n), [0, 1, 0], atol=1e-3)
            elif plane == 'YZ':
                return np.allclose(np.abs(n), [1, 0, 0], atol=1e-3)
            return False

        def rotate_normal(plane, axis, direction):
            """
            Поворачивает нормаль плоскости вокруг указанной оси
            plane: выбранная базовая плоскость ('XY', 'XZ', 'YZ')
            axis: ось вращения ('x', 'y', 'z')
            direction: 'cw' (по часовой) или 'ccw' (против часовой)

            При вращении блокируется противоположная ось, чтобы сохранить перпендикулярность
            """
            nonlocal plane_normal
            axis_vectors = {'x': np.array([1, 0, 0]), 'y': np.array([0, 1, 0]), 'z': np.array([0, 0, 1])}

            angle_degrees = get_angle_in_degrees()
            if direction == 'cw':
                angle_degrees = -angle_degrees

            plane_normal[:] = rotate_vector_around_axis(plane_normal, axis_vectors[axis], angle_degrees)

            # Обновляем состояние кнопок в зависимости от базовости нормали
            if is_normal_baseline(plane):
                # Разблокируем обе оси
                if plane == 'XY':
                    btn_x_cw.config(state='normal')
                    btn_x_ccw.config(state='normal')
                    btn_y_cw.config(state='normal')
                    btn_y_ccw.config(state='normal')
                elif plane == 'XZ':
                    btn_x_cw.config(state='normal')
                    btn_x_ccw.config(state='normal')
                    btn_z_cw.config(state='normal')
                    btn_z_ccw.config(state='normal')
                elif plane == 'YZ':
                    btn_y_cw.config(state='normal')
                    btn_y_ccw.config(state='normal')
                    btn_z_cw.config(state='normal')
                    btn_z_ccw.config(state='normal')
                lock_status_label.config(text="Обе оси доступны", foreground="green")
            else:
                # Блокируем противоположную ось
                if plane == 'XY':
                    if axis == 'x':
                        btn_y_cw.config(state='disabled')
                        btn_y_ccw.config(state='disabled')
                        lock_status_label.config(text="Ось Y заблокирована (вращайте вокруг X)", foreground="orange")
                    elif axis == 'y':
                        btn_x_cw.config(state='disabled')
                        btn_x_ccw.config(state='disabled')
                        lock_status_label.config(text="Ось X заблокирована (вращайте вокруг Y)", foreground="orange")
                elif plane == 'XZ':
                    if axis == 'x':
                        btn_z_cw.config(state='disabled')
                        btn_z_ccw.config(state='disabled')
                        lock_status_label.config(text="Ось Z заблокирована (вращайте вокруг X)", foreground="orange")
                    elif axis == 'z':
                        btn_x_cw.config(state='disabled')
                        btn_x_ccw.config(state='disabled')
                        lock_status_label.config(text="Ось X заблокирована (вращайте вокруг Z)", foreground="orange")
                elif plane == 'YZ':
                    if axis == 'y':
                        btn_z_cw.config(state='disabled')
                        btn_z_ccw.config(state='disabled')
                        lock_status_label.config(text="Ось Z заблокирована (вращайте вокруг Y)", foreground="orange")
                    elif axis == 'z':
                        btn_y_cw.config(state='disabled')
                        btn_y_ccw.config(state='disabled')
                        lock_status_label.config(text="Ось Y заблокирована (вращайте вокруг Z)", foreground="orange")

            update_angles_display()
            if cut_var.get():
                update_scene()

        def reset_normal():
            """Сбрасывает нормаль к базовому состоянию для выбранной плоскости"""
            nonlocal plane_normal
            plane = selected_plane_var.get()
            base_normals = {'XY': np.array([0, 0, 1]), 'XZ': np.array([0, 1, 0]), 'YZ': np.array([1, 0, 0])}

            if plane in base_normals:
                plane_normal[:] = base_normals[plane].copy()

                # Разблокируем все кнопки
                if plane == 'XY':
                    btn_x_cw.config(state='normal')
                    btn_x_ccw.config(state='normal')
                    btn_y_cw.config(state='normal')
                    btn_y_ccw.config(state='normal')
                elif plane == 'XZ':
                    btn_x_cw.config(state='normal')
                    btn_x_ccw.config(state='normal')
                    btn_z_cw.config(state='normal')
                    btn_z_ccw.config(state='normal')
                elif plane == 'YZ':
                    btn_y_cw.config(state='normal')
                    btn_y_ccw.config(state='normal')
                    btn_z_cw.config(state='normal')
                    btn_z_ccw.config(state='normal')

                lock_status_label.config(text="Обе оси доступны", foreground="green")
                update_angles_display()
                if cut_var.get():
                    update_scene()

        def change_base_plane(event=None):
            """Обработчик смены базовой плоскости в выпадающем списке"""
            reset_normal()

        def calculate_current_angles():
            """Вычисляет текущие углы между нормалью и осями X, Y, Z (в градусах)"""
            norm = np.linalg.norm(plane_normal)
            if norm < 1e-10:
                return 0, 0, 0
            n = plane_normal / norm
            return (np.degrees(np.arccos(np.clip(n[0], -1.0, 1.0))),
                    np.degrees(np.arccos(np.clip(n[1], -1.0, 1.0))),
                    np.degrees(np.arccos(np.clip(n[2], -1.0, 1.0))))

        def update_angles_display():
            """Обновляет метки с текущими углами нормали в интерфейсе"""
            try:
                ax, ay, az = calculate_current_angles()
                angle_x_label.config(text=f"{ax:.1f}")
                angle_y_label.config(text=f"{ay:.1f}")
                angle_z_label.config(text=f"{az:.1f}")
            except:
                pass

        def toggle_units():
            """
            Переключает единицы измерения угла между градусами и радианами
            Автоматически конвертирует текущее значение
            """
            current_value = rotation_angle_var.get()
            if use_radians_var.get():
                rotation_angle_var.set(np.radians(current_value))
                angle_units_label.config(text="рад")
            else:
                rotation_angle_var.set(np.degrees(current_value))
                angle_units_label.config(text="град")
            angle_entry_var.set(f"{rotation_angle_var.get():.4f}")

        def validate_positive_key(event):
            """
            Обработчик нажатия клавиш для положительных чисел
            Разрешает: цифры, BackSpace, Delete, стрелки, одну точку/запятую
            Запрещает: буквы, минус, вторую точку
            """
            entry = event.widget
            current_text = entry.get()

            if event.keysym in ('BackSpace', 'Delete', 'Left', 'Right', 'Home', 'End', 'Control_L', 'Control_R'):
                return
            if event.char.isdigit():
                return
            if event.char in ('.', ','):
                # Проверяем, есть ли уже точка в поле
                if '.' in current_text:
                    return 'break'
                return
            # Запрещаем все остальные символы (буквы, минус и т.д.)
            return 'break'

        def on_angle_key_release(event):
            """Заменяет запятую на точку при вводе"""
            if ',' in angle_entry_var.get():
                angle_entry_var.set(angle_entry_var.get().replace(',', '.'))

        def normalize_angle(value, is_radians=False):
            """
            Нормализует угол к стандартному диапазону:
            - Для градусов: [0, 360)
            - Для радиан: [0, 2π)
            """
            if is_radians:
                two_pi = 2 * np.pi
                value = value % two_pi if value >= two_pi else value
                return 0.0 if abs(value - two_pi) < 1e-10 else value
            else:
                value = value % 360 if value >= 360 else value
                return 0.0 if abs(value - 360) < 1e-10 else value

        def validate_positive_focus_out(event, var):
            """
            Обработчик потери фокуса для положительных чисел
            Заменяет запятую на точку и нормализует значение
            """
            entry = event.widget
            current = entry.get()

            # Заменяем запятую на точку
            if ',' in current:
                current = current.replace(',', '.')
                entry.delete(0, tk.END)
                entry.insert(0, current)

            if current in ('', '.'):
                var.set(f"{var.get():.4f}")
                return

            try:
                value = float(current)
                if value < 0:
                    value = -value  # Делаем положительным
                var.set(f"{value:.4f}")
            except:
                var.set(f"{var.get():.4f}")

        def on_angle_enter(event, var):
            """Обработчик нажатия Enter в поле ввода угла"""
            validate_positive_focus_out(event, var)
            event.widget.tk_focusNext().focus()
            return 'break'

        def on_angle_focus_in(event):
            """Обработчик получения фокуса полем ввода угла - выделяет весь текст"""
            event.widget.select_range(0, tk.END)
            event.widget.icursor(tk.END)

        def on_angle_paste(event):
            """Обработчик вставки из буфера обмена в поле ввода угла"""
            event.widget.after(10, validate_paste_content, event.widget)
            return 'break'

        def validate_paste_content(widget):
            """
            Проверяет и корректирует вставленное содержимое
            Оставляет только цифры и первую точку, заменяет запятую на точку
            """
            current = angle_entry_var.get()
            cleaned = ''
            dots = 0
            for c in current:
                if c.isdigit():
                    cleaned += c
                elif c in ('.', ','):
                    if dots == 0:
                        cleaned += '.'
                        dots += 1
            if cleaned in ('', '.'):
                angle_entry_var.set(f"{rotation_angle_var.get():.4f}")
                return
            try:
                value = float(cleaned)
                is_rad = use_radians_var.get()
                norm_val = normalize_angle(value, is_rad)
                angle_entry_var.set(f"{norm_val:.4f}")
                rotation_angle_var.set(norm_val)
            except:
                angle_entry_var.set(f"{rotation_angle_var.get():.4f}")

        ### График на плоскости ###

        # Функция для отображения окна с границами плоскости
        def show_plane_bounds():
            """Создает 2D окно с графиком на плоскости"""
            bounds = get_plane_bounds()

            if bounds is None:
                # Показываем сообщение об ошибке
                error_window = tk.Toplevel()
                error_window.title("Ошибка")
                error_window.geometry("300x150")
                error_window.configure(bg="#f0f0f0")

                tk.Label(
                    error_window,
                    text="❌ Плоскость не включена или\nне пересекает объем данных!",
                    bg="#f0f0f0",
                    fg="black",
                    font=("Arial", 11)
                ).pack(expand=True, pady=20)

                tk.Button(
                    error_window,
                    text="OK",
                    command=error_window.destroy,
                    bg="#4CAF50",
                    fg="white"
                ).pack(pady=10)
                return

            # Создаем новое окно
            plane_window = tk.Toplevel()
            plane_window.title("Границы рассекающей плоскости и линии пересечения")
            plane_window.geometry("1400x800")

            # Делаем окно независимым
            plane_window.transient()
            plane_window.grab_release()
            plane_window.focus_force()

            # НАСТРОЙКА ГЛАВНОГО ОКНА
            plane_window.grid_rowconfigure(0, weight=1)
            plane_window.grid_columnconfigure(0, weight=4)  # График - 4 части
            plane_window.grid_columnconfigure(1, weight=2)  # Виджеты - 2 части

            # ========== ЛЕВАЯ ЧАСТЬ: ГРАФИК ==========
            plot_frame = tk.Frame(plane_window, borderwidth=1)
            plot_frame.grid(row=0, column=0, sticky="nsew", padx=(4, 2), pady=5)
            plot_frame.grid_rowconfigure(0, weight=1)
            plot_frame.grid_columnconfigure(0, weight=1)

            plot_container = tk.Frame(plot_frame)
            plot_container.pack(fill='both', expand=True)

            # ========== ПРАВАЯ ЧАСТЬ: ИНФОРМАЦИЯ ==========
            info_frame = ttk.LabelFrame(plane_window, text="Информация о плоскости", padding=10)
            info_frame.grid(row=0, column=1, sticky="nsew", padx=(2, 4), pady=5)

            # ========== СОЗДАНИЕ ГРАФИКА ==========
            fig = Figure(figsize=(8, 6))
            ax_2d = fig.add_subplot(111)
            fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.08)

            # Получаем вершины
            vertices = bounds['vertices_2d']
            vertices_3d = bounds['vertices_3d']
            closed_vertices = np.vstack([vertices, vertices[0]])

            # Рисуем границу плоскости (заливка)
            ax_2d.fill(closed_vertices[:, 0], closed_vertices[:, 1],
                       alpha=0.2, color='green', label='Граница плоскости')

            # Рисуем контур границы
            ax_2d.plot(closed_vertices[:, 0], closed_vertices[:, 1],
                       linewidth=2, color='green', linestyle='--', label='Контур')

            # ========== РИСУЕМ ЛИНИИ ПЕРЕСЕЧЕНИЯ ==========
            if cut_var.get() and intersection_segments:
                # Получаем базисные векторы плоскости
                normal = plane_normal / np.linalg.norm(plane_normal)

                # Создаем базисные векторы
                # Сначала пробуем ось Z, если нормаль коллинеарна Z - используем X
                if not np.allclose(np.abs(normal), [0, 0, 1], atol=1e-3):
                    basis1 = np.cross(normal, [0, 0, 1])  # Векторное произведение с осью Z
                else:
                    basis1 = np.cross(normal, [0, 1, 0])  # Векторное произведение с осью Y
                basis1 = basis1 / np.linalg.norm(basis1)
                basis1 = -basis1

                basis2 = np.cross(normal, basis1)
                basis2 = basis2 / np.linalg.norm(basis2)

                # Проецируем отрезки на плоскость и рисуем
                all_points = []
                for seg in intersection_segments:
                    p1_3d, p2_3d = seg

                    vec1 = p1_3d - plane_point
                    vec2 = p2_3d - plane_point

                    u1 = np.dot(vec1, basis1)
                    v1 = np.dot(vec1, basis2)
                    u2 = np.dot(vec2, basis1)
                    v2 = np.dot(vec2, basis2)

                    ax_2d.plot([u1, u2], [v1, v2], linewidth=1.5, color='red', alpha=0.8)
                    all_points.extend([(u1, v1), (u2, v2)])

                # Добавляем легенду для отрезков
                ax_2d.plot([], [], linewidth=1.5, color='red', alpha=0.8,
                           label=f'Линии пересечения ({len(intersection_segments)})')

            # Отмечаем вершины границы
            for i, (x, y) in enumerate(vertices):
                ax_2d.scatter(x, y, c='green', s=60, zorder=5)
                ax_2d.annotate(f'  {i + 1}', (x, y), fontsize=10, fontweight='bold',
                               color='green', va='center')

            # Отмечаем центр
            ax_2d.scatter(bounds['center_2d'][0], bounds['center_2d'][1],
                          c='yellow', s=120, marker='+', linewidths=2, label='Центр',
                          zorder=5)

            # Настройка графика
            ax_2d.set_xlabel('U координата (базис 1)', fontsize=10)
            ax_2d.set_ylabel('V координата (базис 2)', fontsize=10)
            ax_2d.grid(True, alpha=0.3, linestyle='--')

            # Границы
            margin = max(bounds['width'], bounds['height']) * 0.1
            initial_xlim = (np.min(vertices[:, 0]) - margin, np.max(vertices[:, 0]) + margin)
            initial_ylim = (np.min(vertices[:, 1]) - margin, np.max(vertices[:, 1]) + margin)
            ax_2d.set_xlim(initial_xlim)
            ax_2d.set_ylim(initial_ylim)

            # Встраиваем график
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            canvas_2d = FigureCanvasTkAgg(fig, master=plot_container)
            canvas_widget = canvas_2d.get_tk_widget()
            canvas_widget.pack(fill='both', expand=True)
            canvas_2d.draw()

            # ========== ПАНЕЛЬ ИНСТРУМЕНТОВ ==========
            toolbar_frame = tk.Frame(plot_container)
            toolbar_frame.pack(fill='x', pady=(5, 0), side='bottom')

            # Переменные
            is_panning = False
            last_x = 0
            last_y = 0
            keep_aspect_var = tk.BooleanVar(value=False)

            # Функции
            def toggle_aspect():
                if keep_aspect_var.get():
                    ax_2d.set_aspect('equal')
                else:
                    ax_2d.set_aspect('auto')
                canvas_2d.draw()

            def reset_view():
                ax_2d.set_xlim(initial_xlim)
                ax_2d.set_ylim(initial_ylim)
                if keep_aspect_var.get():
                    ax_2d.set_aspect('equal')
                else:
                    ax_2d.set_aspect('auto')
                canvas_2d.draw()

            def start_pan(event):
                nonlocal is_panning, last_x, last_y
                is_panning = True
                last_x = event.x
                last_y = event.y

            def pan_with_mouse(event):
                nonlocal is_panning, last_x, last_y
                if is_panning:
                    dx = event.x - last_x
                    dy = event.y - last_y
                    xlim = ax_2d.get_xlim()
                    ylim = ax_2d.get_ylim()
                    x_range = xlim[1] - xlim[0]
                    y_range = ylim[1] - ylim[0]
                    sensitivity = 0.001
                    ax_2d.set_xlim(xlim[0] - dx * x_range * sensitivity,
                                   xlim[1] - dx * x_range * sensitivity)
                    ax_2d.set_ylim(ylim[0] + dy * y_range * sensitivity,
                                   ylim[1] + dy * y_range * sensitivity)
                    last_x = event.x
                    last_y = event.y
                    canvas_2d.draw()

            def stop_pan(event):
                nonlocal is_panning
                is_panning = False

            def zoom_with_mouse(event):
                xlim = ax_2d.get_xlim()
                ylim = ax_2d.get_ylim()

                x = event.x
                y = event.y
                inv = ax_2d.transData.inverted()
                x_data, y_data = inv.transform((x, y))

                zoom_factor = 1.1
                if hasattr(event, 'delta') and event.delta > 0:
                    scale_factor = 1 / zoom_factor
                else:
                    scale_factor = zoom_factor

                new_xlim = (x_data - (x_data - xlim[0]) * scale_factor,
                            x_data + (xlim[1] - x_data) * scale_factor)
                new_ylim = (y_data - (y_data - ylim[0]) * scale_factor,
                            y_data + (ylim[1] - y_data) * scale_factor)

                ax_2d.set_xlim(new_xlim)
                ax_2d.set_ylim(new_ylim)
                canvas_2d.draw()

            # Кнопки
            reset_view_btn = tk.Button(toolbar_frame, text="Сбросить вид",
                                       command=reset_view, width=12,
                                       bg="#4CAF50", fg="white")
            reset_view_btn.pack(side='left', padx=2)

            aspect_check = tk.Checkbutton(toolbar_frame, text="Сохранять пропорции",
                                          variable=keep_aspect_var,
                                          command=toggle_aspect)
            aspect_check.pack(side='left', padx=10)

            zoom_info_label = tk.Label(toolbar_frame, text="ЛКМ - панорамирование | Колесо - зум",
                                       font=('Arial', 8))
            zoom_info_label.pack(side='right', padx=5)

            # События мыши
            canvas_widget.bind("<ButtonPress-1>", start_pan)
            canvas_widget.bind("<B1-Motion>", pan_with_mouse)
            canvas_widget.bind("<ButtonRelease-1>", stop_pan)
            canvas_widget.bind("<MouseWheel>", zoom_with_mouse)
            canvas_widget.bind("<Button-4>", zoom_with_mouse)
            canvas_widget.bind("<Button-5>", zoom_with_mouse)

            ax_2d.set_aspect('auto')

            # ========== ИНФОРМАЦИОННАЯ ПАНЕЛЬ ==========

            # Блок с центром
            center_frame = ttk.LabelFrame(info_frame, text="Центр плоскости", padding=5)
            center_frame.pack(fill='x', pady=(0, 10))

            tk.Label(center_frame, text="Локальные координаты:", font=("Arial", 9)).pack(anchor="w", pady=2)
            tk.Label(center_frame, text=f"({bounds['center_2d'][0]:.4f}, {bounds['center_2d'][1]:.4f})",
                     font=("Courier", 9, "bold"), fg="blue").pack(anchor="w", pady=(0, 5))

            tk.Label(center_frame, text="3D координаты:", font=("Arial", 9)).pack(anchor="w", pady=2)
            tk.Label(center_frame,
                     text=f"({bounds['center_3d'][0]:.4f}, {bounds['center_3d'][1]:.4f}, {bounds['center_3d'][2]:.4f})",
                     font=("Courier", 9, "bold"), fg="blue").pack(anchor="w")

            # Блок с отрезками пересечения (вместо вершин)
            segments_frame = ttk.LabelFrame(info_frame,
                                            text=f"Отрезки пересечения ({len(intersection_segments) if intersection_segments else 0})",
                                            padding=5)
            segments_frame.pack(fill='both', expand=True, pady=(0, 10))

            # Контейнер с прокруткой для таблицы отрезков
            tree_container = ttk.Frame(segments_frame)
            tree_container.pack(fill='both', expand=True)

            tree_scroll_y = ttk.Scrollbar(tree_container)
            tree_scroll_y.pack(side='right', fill='y')

            tree_scroll_x = ttk.Scrollbar(tree_container, orient='horizontal')
            tree_scroll_x.pack(side='bottom', fill='x')

            # Уменьшенная таблица отрезков (компактная)
            columns = ("#", "Точка 1 (U,V)", "Точка 2 (U,V)")
            tree = ttk.Treeview(tree_container, columns=columns, show="headings",
                                yscrollcommand=tree_scroll_y.set,
                                xscrollcommand=tree_scroll_x.set,
                                height=min(12, len(intersection_segments) if intersection_segments else 0))

            tree.heading("#", text="№")
            tree.heading("Точка 1 (U,V)", text="Точка 1 (U,V)")
            tree.heading("Точка 2 (U,V)", text="Точка 2 (U,V)")

            # Уменьшенная ширина столбцов
            tree.column("#", width=35, anchor="center")
            tree.column("Точка 1 (U,V)", width=110, anchor="center")
            tree.column("Точка 2 (U,V)", width=110, anchor="center")

            # Заполняем таблицу отрезками (с 3 знаками после запятой)
            if intersection_segments:
                # Получаем базисные векторы для проецирования
                normal = plane_normal / np.linalg.norm(plane_normal)
                # Сначала пробуем ось Z, если нормаль коллинеарна Z - используем X
                if not np.allclose(np.abs(normal), [0, 0, 1], atol=1e-3):
                    basis1 = np.cross(normal, [0, 0, 1])  # Векторное произведение с осью Z
                else:
                    basis1 = np.cross(normal, [0, 1, 0])  # Векторное произведение с осью Y
                basis1 = basis1 / np.linalg.norm(basis1)
                basis1= -basis1

                basis2 = np.cross(normal, basis1)
                basis2 = basis2 / np.linalg.norm(basis2)

                for i, seg in enumerate(intersection_segments):
                    p1_3d, p2_3d = seg

                    # Проецируем на плоскость
                    vec1 = p1_3d - plane_point
                    vec2 = p2_3d - plane_point

                    u1 = np.dot(vec1, basis1)
                    v1 = np.dot(vec1, basis2)
                    u2 = np.dot(vec2, basis1)
                    v2 = np.dot(vec2, basis2)

                    # Форматируем с 3 знаками после запятой
                    tree.insert("", 'end', values=(
                        i + 1,
                        f"({u1:.3f}, {v1:.3f})",
                        f"({u2:.3f}, {v2:.3f})"
                    ))

            tree.pack(fill='both', expand=True)
            tree_scroll_y.config(command=tree.yview)
            tree_scroll_x.config(command=tree.xview)

            def show_3d_coords():
                """Показывает окно с 3D координатами отрезков"""
                if not intersection_segments:
                    return

                coords_window = tk.Toplevel(plane_window)
                coords_window.title("3D координаты отрезков")
                coords_window.geometry("700x500")

                # Создаем таблицу для 3D координат
                coord_frame = ttk.Frame(coords_window)
                coord_frame.pack(fill='both', expand=True, padx=10, pady=10)

                coord_scroll_y = ttk.Scrollbar(coord_frame)
                coord_scroll_y.pack(side='right', fill='y')

                coord_scroll_x = ttk.Scrollbar(coord_frame, orient='horizontal')
                coord_scroll_x.pack(side='bottom', fill='x')

                coord_columns = ("#", "Точка 1 (X,Y,Z)", "Точка 2 (X,Y,Z)")
                coord_tree = ttk.Treeview(coord_frame, columns=coord_columns, show="headings",
                                          yscrollcommand=coord_scroll_y.set,
                                          xscrollcommand=coord_scroll_x.set,
                                          height=min(15, len(intersection_segments)))

                coord_tree.heading("#", text="№")
                coord_tree.heading("Точка 1 (X,Y,Z)", text="Точка 1 (X,Y,Z)")
                coord_tree.heading("Точка 2 (X,Y,Z)", text="Точка 2 (X,Y,Z)")

                coord_tree.column("#", width=50, anchor="center")
                coord_tree.column("Точка 1 (X,Y,Z)", width=300, anchor="center")
                coord_tree.column("Точка 2 (X,Y,Z)", width=300, anchor="center")

                for i, seg in enumerate(intersection_segments):
                    p1, p2 = seg
                    coord_tree.insert("", 'end', values=(
                        i + 1,
                        f"({p1[0]:.3f}, {p1[1]:.3f}, {p1[2]:.3f})",
                        f"({p2[0]:.3f}, {p2[1]:.3f}, {p2[2]:.3f})"
                    ))

                coord_tree.pack(fill='both', expand=True)
                coord_scroll_y.config(command=coord_tree.yview)
                coord_scroll_x.config(command=coord_tree.xview)

                # Фрейм для кнопок
                button_frame_coords = ttk.Frame(coords_window)
                button_frame_coords.pack(fill='x', pady=10)

                # Увеличенная кнопка закрытия
                close_btn = tk.Button(button_frame_coords, text="✖ ЗАКРЫТЬ ✖",
                                      command=coords_window.destroy,
                                      bg="#f44336", fg="white",
                                      font=("Arial", 12, "bold"),
                                      padx=20, pady=5)
                close_btn.pack(expand=True)

                # Кнопка сохранения 3D координат
                def save_3d_coords():
                    from datetime import datetime
                    filename = f"intersection_3d_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

                    with open(filename, 'w', encoding='utf-8') as f:
                        f.write("3D КООРДИНАТЫ ОТРЕЗКОВ ПЕРЕСЕЧЕНИЯ\n")
                        f.write("=" * 70 + "\n\n")
                        for i, seg in enumerate(intersection_segments):
                            p1, p2 = seg
                            f.write(f"{i + 1}: ({p1[0]:.6f}, {p1[1]:.6f}, {p1[2]:.6f}) -> ")
                            f.write(f"({p2[0]:.6f}, {p2[1]:.6f}, {p2[2]:.6f})\n")

                    save_notify = tk.Toplevel(coords_window)
                    save_notify.title("Сохранено")
                    save_notify.geometry("250x80")
                    save_notify.configure(bg="#f0f0f0")
                    tk.Label(save_notify, text=f"✓ Сохранено в {filename}",
                             bg="#f0f0f0", fg="green").pack(expand=True, pady=20)
                    save_notify.after(2000, save_notify.destroy)

                save_btn = tk.Button(button_frame_coords, text="💾 Сохранить",
                                     command=save_3d_coords,
                                     bg="#4CAF50", fg="white",
                                     font=("Arial", 10, "bold"),
                                     padx=15, pady=3)
                save_btn.pack(side='left', expand=True, padx=10)

                close_btn.pack(side='right', expand=True, padx=10)

            # Кнопки (добавляем создание button_frame)
            button_frame = ttk.Frame(info_frame)
            button_frame.pack(fill='x', pady=(0, 5))

            def save_bounds_info():
                from datetime import datetime
                filename = f"plane_bounds_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

                with open(filename, 'w', encoding='utf-8') as f:
                    f.write("=" * 80 + "\n")
                    f.write("ГРАНИЦЫ РАССЕКАЮЩЕЙ ПЛОСКОСТИ\n")
                    f.write("=" * 80 + "\n\n")
                    f.write(f"Центр (локальные): ({bounds['center_2d'][0]:.6f}, {bounds['center_2d'][1]:.6f})\n")
                    f.write(
                        f"Центр (3D): ({bounds['center_3d'][0]:.6f}, {bounds['center_3d'][1]:.6f}, {bounds['center_3d'][2]:.6f})\n\n")

                    f.write("ОТРЕЗКИ ПЕРЕСЕЧЕНИЯ:\n")
                    f.write("=" * 80 + "\n")
                    for i, seg in enumerate(intersection_segments):
                        p1, p2 = seg
                        f.write(f"{i + 1}: ({p1[0]:.6f}, {p1[1]:.6f}, {p1[2]:.6f}) -> ")
                        f.write(f"({p2[0]:.6f}, {p2[1]:.6f}, {p2[2]:.6f})\n")

                save_notify = tk.Toplevel(plane_window)
                save_notify.title("Сохранено")
                save_notify.geometry("300x100")
                save_notify.configure(bg="#f0f0f0")
                save_notify.transient(plane_window)
                tk.Label(save_notify, text=f"✓ Сохранено в {filename}",
                         bg="#f0f0f0", fg="green", font=("Arial", 10)).pack(expand=True, pady=20)
                save_notify.after(2000, save_notify.destroy)

            def copy_to_clipboard():
                clipboard_text = "№\tТочка 1 (U,V)\tТочка 2 (U,V)\n"
                clipboard_text += "-" * 50 + "\n"
                for i, seg in enumerate(intersection_segments):
                    p1, p2 = seg
                    # Получаем базисные векторы для проецирования
                    normal = plane_normal / np.linalg.norm(plane_normal)
                    # Сначала пробуем ось Z, если нормаль коллинеарна Z - используем Y
                    if not np.allclose(np.abs(normal), [0, 0, 1], atol=1e-3):
                        basis1 = np.cross(normal, [0, 0, 1])
                    else:
                        basis1 = np.cross(normal, [0, 1, 0])
                    basis1 = basis1 / np.linalg.norm(basis1)
                    basis1 = -basis1

                    basis2 = np.cross(normal, basis1)
                    basis2 = basis2 / np.linalg.norm(basis2)

                    vec1 = p1 - plane_point
                    vec2 = p2 - plane_point

                    u1 = np.dot(vec1, basis1)
                    v1 = np.dot(vec1, basis2)
                    u2 = np.dot(vec2, basis1)
                    v2 = np.dot(vec2, basis2)

                    clipboard_text += f"{i + 1}\t({u1:.3f}, {v1:.3f})\t({u2:.3f}, {v2:.3f})\n"

                plane_window.clipboard_clear()
                plane_window.clipboard_append(clipboard_text)

                copy_notify = tk.Toplevel(plane_window)
                copy_notify.title("Скопировано")
                copy_notify.geometry("250x80")
                copy_notify.configure(bg="#f0f0f0")
                copy_notify.transient(plane_window)
                tk.Label(copy_notify, text="✓ Таблица скопирована",
                         bg="#f0f0f0", fg="green", font=("Arial", 10)).pack(expand=True, pady=15)
                copy_notify.after(1500, copy_notify.destroy)

            # Кнопка для просмотра 3D координат
            coords_btn = ttk.Button(segments_frame, text="Показать 3D координаты", command=show_3d_coords)
            coords_btn.pack(pady=5)

            # Создаем button_frame и добавляем кнопки
            button_frame = ttk.Frame(info_frame)
            button_frame.pack(fill='x', pady=(0, 5))

            ttk.Button(button_frame, text="💾 Сохранить данные", command=save_bounds_info).pack(fill='x', pady=2)
            ttk.Button(button_frame, text="📋 Копировать таблицу", command=copy_to_clipboard).pack(fill='x', pady=2)
            ttk.Button(button_frame, text="❌ Закрыть", command=plane_window.destroy).pack(fill='x', pady=2)

        # ==================== ФУНКЦИИ РЕЖИМА КОРОБКИ ====================

        # Список для хранения плоскостей коробки
        box_planes_list = []

        def create_box_planes():
            """Создает 6 плоскостей коробки: прозрачная заливка + непрозрачные границы"""
            nonlocal box_planes_list

            # Удаляем старые плоскости
            remove_box_planes()

            if not box_mode_var.get():
                return

            from mpl_toolkits.mplot3d.art3d import Poly3DCollection
            from mpl_toolkits.mplot3d.art3d import Line3DCollection

            # Параметры
            FILL_ALPHA = 0.0 if hide_box_planes_var.get() else 0.25
            EDGE_ALPHA = 0.0 if hide_box_planes_var.get() else 1.0
            EDGE_WIDTH = 2.5

            # Получаем текущие значения смещенных граней
            x_min_val = face_offsets["X_min (красный)"]
            x_max_val = face_offsets["X_max (оранжевый)"]
            y_min_val = face_offsets["Y_min (зеленый)"]
            y_max_val = face_offsets["Y_max (светло-зеленый)"]
            z_min_val = face_offsets["Z_min (синий)"]
            z_max_val = face_offsets["Z_max (голубой)"]

            # Данные граней (вершины и ребра)
            faces = [
                {
                    'vertices': [
                        [x_min_val, y_min, z_min],
                        [x_min_val, y_max, z_min],
                        [x_min_val, y_max, z_max],
                        [x_min_val, y_min, z_max]
                    ],
                    'color': face_colors["X_min (красный)"],
                    'edges': [
                        [[x_min_val, y_min, z_min], [x_min_val, y_max, z_min]],
                        [[x_min_val, y_max, z_min], [x_min_val, y_max, z_max]],
                        [[x_min_val, y_max, z_max], [x_min_val, y_min, z_max]],
                        [[x_min_val, y_min, z_max], [x_min_val, y_min, z_min]]
                    ]
                },
                {
                    'vertices': [
                        [x_max_val, y_min, z_min],
                        [x_max_val, y_max, z_min],
                        [x_max_val, y_max, z_max],
                        [x_max_val, y_min, z_max]
                    ],
                    'color': face_colors["X_max (оранжевый)"],
                    'edges': [
                        [[x_max_val, y_min, z_min], [x_max_val, y_max, z_min]],
                        [[x_max_val, y_max, z_min], [x_max_val, y_max, z_max]],
                        [[x_max_val, y_max, z_max], [x_max_val, y_min, z_max]],
                        [[x_max_val, y_min, z_max], [x_max_val, y_min, z_min]]
                    ]
                },
                {
                    'vertices': [
                        [x_min, y_min_val, z_min],
                        [x_max, y_min_val, z_min],
                        [x_max, y_min_val, z_max],
                        [x_min, y_min_val, z_max]
                    ],
                    'color': face_colors["Y_min (зеленый)"],
                    'edges': [
                        [[x_min, y_min_val, z_min], [x_max, y_min_val, z_min]],
                        [[x_max, y_min_val, z_min], [x_max, y_min_val, z_max]],
                        [[x_max, y_min_val, z_max], [x_min, y_min_val, z_max]],
                        [[x_min, y_min_val, z_max], [x_min, y_min_val, z_min]]
                    ]
                },
                {
                    'vertices': [
                        [x_min, y_max_val, z_min],
                        [x_max, y_max_val, z_min],
                        [x_max, y_max_val, z_max],
                        [x_min, y_max_val, z_max]
                    ],
                    'color': face_colors["Y_max (светло-зеленый)"],
                    'edges': [
                        [[x_min, y_max_val, z_min], [x_max, y_max_val, z_min]],
                        [[x_max, y_max_val, z_min], [x_max, y_max_val, z_max]],
                        [[x_max, y_max_val, z_max], [x_min, y_max_val, z_max]],
                        [[x_min, y_max_val, z_max], [x_min, y_max_val, z_min]]
                    ]
                },
                {
                    'vertices': [
                        [x_min, y_min, z_min_val],
                        [x_max, y_min, z_min_val],
                        [x_max, y_max, z_min_val],
                        [x_min, y_max, z_min_val]
                    ],
                    'color': face_colors["Z_min (синий)"],
                    'edges': [
                        [[x_min, y_min, z_min_val], [x_max, y_min, z_min_val]],
                        [[x_max, y_min, z_min_val], [x_max, y_max, z_min_val]],
                        [[x_max, y_max, z_min_val], [x_min, y_max, z_min_val]],
                        [[x_min, y_max, z_min_val], [x_min, y_min, z_min_val]]
                    ]
                },
                {
                    'vertices': [
                        [x_min, y_min, z_max_val],
                        [x_max, y_min, z_max_val],
                        [x_max, y_max, z_max_val],
                        [x_min, y_max, z_max_val]
                    ],
                    'color': face_colors["Z_max (голубой)"],
                    'edges': [
                        [[x_min, y_min, z_max_val], [x_max, y_min, z_max_val]],
                        [[x_max, y_min, z_max_val], [x_max, y_max, z_max_val]],
                        [[x_max, y_max, z_max_val], [x_min, y_max, z_max_val]],
                        [[x_min, y_max, z_max_val], [x_min, y_min, z_max_val]]
                    ]
                }
            ]

            for face in faces:
                # 1. Создаем заливку
                fill = Poly3DCollection([face['vertices']], alpha=FILL_ALPHA,
                                        facecolor=face['color'],
                                        edgecolor='none',
                                        linewidth=0)
                box_planes_list.append(ax.add_collection3d(fill))

                # 2. Создаем границы
                edges = Line3DCollection(face['edges'], color=face['color'],
                                         linewidth=EDGE_WIDTH, alpha=EDGE_ALPHA)
                box_planes_list.append(ax.add_collection3d(edges))

            canvas.draw_idle()

        def update_box_planes_visibility():
            """Обновляет видимость плоскостей коробки в зависимости от чекбокса"""
            if hide_box_planes_var.get():
                # Скрываем плоскости - устанавливаем alpha=0
                for item in box_planes_list:
                    try:
                        if isinstance(item, Poly3DCollection):
                            item.set_alpha(0)
                        elif hasattr(item, 'set_alpha'):
                            item.set_alpha(0)
                    except:
                        pass
            else:
                # Показываем плоскости - восстанавливаем alpha
                FILL_ALPHA = 0.25
                EDGE_WIDTH = 2.5

                for i, item in enumerate(box_planes_list):
                    try:
                        if i % 2 == 0:  # Четные - заливка
                            item.set_alpha(FILL_ALPHA)
                        else:  # Нечетные - границы
                            item.set_alpha(1.0)
                    except:
                        pass
            canvas.draw_idle()

        def remove_box_planes():
            """Удаляет все плоскости коробки"""
            nonlocal box_planes_list
            for item in box_planes_list:
                try:
                    item.remove()
                except:
                    pass
            box_planes_list = []
            canvas.draw_idle()

        def increment_box_offset():
            """Увеличивает смещение на шаг"""
            try:
                face_name = selected_face_var.get()
                current = face_offsets[face_name]

                # Определяем шаг в зависимости от грани
                if "X" in face_name:
                    step = x_shag
                elif "Y" in face_name:
                    step = y_shag
                else:
                    step = z_shag

                new_value = current + step
                box_offset_var.set(new_value)
                box_offset_entry.delete(0, tk.END)
                box_offset_entry.insert(0, f"{new_value:.4f}")
                update_box_plane_offset()  # Здесь уже будет обновление сцены
            except Exception as e:
                print(f"Ошибка increment: {e}")

        def decrement_box_offset():
            """Уменьшает смещение на шаг"""
            try:
                face_name = selected_face_var.get()
                current = face_offsets[face_name]

                # Определяем шаг в зависимости от грани
                if "X" in face_name:
                    step = x_shag
                elif "Y" in face_name:
                    step = y_shag
                else:
                    step = z_shag

                new_value = current - step
                box_offset_var.set(new_value)
                box_offset_entry.delete(0, tk.END)
                box_offset_entry.insert(0, f"{new_value:.4f}")
                update_box_plane_offset()  # Здесь уже будет обновление сцены
            except Exception as e:
                print(f"Ошибка decrement: {e}")

        def update_box_plane_offset():
            """Обновляет смещение выбранной грани и перестраивает сцену"""
            if not box_mode_var.get():
                return

            try:
                face_name = selected_face_var.get()
                new_offset = box_offset_var.get()
            except (tk.TclError, ValueError):
                # Восстанавливаем значение из словаря
                face_name = selected_face_var.get()
                box_offset_var.set(face_offsets.get(face_name, 0))
                return

            # Обновляем значение в словаре
            face_offsets[face_name] = new_offset

            # Пересоздаем плоскости коробки
            create_box_planes()

            # ОБНОВЛЯЕМ ПОВЕРХНОСТЬ (меняется разделение на внутри/снаружи)
            update_scene()

            # Обновляем информационный текст
            update_info_text()

        def reset_all_box_offsets():
            """Сбрасывает смещение всех граней к исходным значениям"""
            face_offsets["X_min (красный)"] = x_min
            face_offsets["X_max (оранжевый)"] = x_max
            face_offsets["Y_min (зеленый)"] = y_min
            face_offsets["Y_max (светло-зеленый)"] = y_max
            face_offsets["Z_min (синий)"] = z_min
            face_offsets["Z_max (голубой)"] = z_max

            # Обновляем поле ввода
            current_face = selected_face_var.get()
            box_offset_var.set(face_offsets[current_face])
            box_offset_entry.delete(0, tk.END)
            box_offset_entry.insert(0, f"{face_offsets[current_face]:.4f}")

            # Пересоздаем плоскости и обновляем сцену
            if box_mode_var.get():
                create_box_planes()
                update_scene()  # Обновляем поверхность

            update_info_text()

        ### Дополнительные функции ###

        # Функция обновления прозрачности
        def update_alpha():
            if surf_collection is not None and isinstance(surf_collection, list):
                if box_mode_var.get():
                    # РЕЖИМ КОРОБКИ: alpha1 - фигура ВНУТРИ коробки, alpha2 - фигура СНАРУЖИ коробки

                    # Вся поверхность разбита на части (внутри/снаружи)
                    # Полигоны внутри коробки - alpha1
                    # Полигоны снаружи коробки - alpha2

                    if len(surf_collection) > 0 and surf_collection[0] is not None:
                        surf_collection[0].set_alpha(alpha1.get())  # Внутри
                        if hide_polgrid_var.get():
                            colors = surf_collection[0].get_facecolor()
                            if colors is not None and len(colors) > 0:
                                edge_colors = [list(c[:3]) + [alpha1.get()] for c in colors]
                                surf_collection[0].set_edgecolor(edge_colors)

                    if len(surf_collection) > 1 and surf_collection[1] is not None:
                        surf_collection[1].set_alpha(alpha2.get())  # Снаружи
                        if hide_polgrid_var.get():
                            colors = surf_collection[1].get_facecolor()
                            if colors is not None and len(colors) > 0:
                                edge_colors = [list(c[:3]) + [alpha2.get()] for c in colors]
                                surf_collection[1].set_edgecolor(edge_colors)

                elif cut_var.get():
                    # РЕЖИМ РАЗРЕЗА: alpha1 - за плоскостью, alpha2 - перед плоскостью
                    if len(surf_collection) > 0 and surf_collection[0] is not None:
                        surf_collection[0].set_alpha(alpha1.get())
                        if hide_polgrid_var.get():
                            colors = surf_collection[0].get_facecolor()
                            if colors is not None and len(colors) > 0:
                                edge_colors = [list(c[:3]) + [alpha1.get()] for c in colors]
                                surf_collection[0].set_edgecolor(edge_colors)

                    if len(surf_collection) > 1 and surf_collection[1] is not None:
                        surf_collection[1].set_alpha(alpha2.get())
                        if hide_polgrid_var.get():
                            colors = surf_collection[1].get_facecolor()
                            if colors is not None and len(colors) > 0:
                                edge_colors = [list(c[:3]) + [alpha2.get()] for c in colors]
                                surf_collection[1].set_edgecolor(edge_colors)
                else:
                    # ОБЫЧНЫЙ РЕЖИМ: alpha1 - вся поверхность
                    for collection in surf_collection:
                        if collection is not None:
                            collection.set_alpha(alpha1.get())
                            if hide_polgrid_var.get():
                                colors = collection.get_facecolor()
                                if colors is not None and len(colors) > 0:
                                    edge_colors = [list(c[:3]) + [alpha1.get()] for c in colors]
                                    collection.set_edgecolor(edge_colors)

                fig.canvas.draw_idle()

        # Функция для смены палитры
        def change_colormap(*args):
            nonlocal current_cmap_name
            current_cmap_name = selected_cmap.get()

            # Обновление превью
            preview_img.set_cmap(current_cmap_name)
            preview_canvas.draw()

            # Перерисовка графика
            update_scene()

        ####################################
        ### Элементы управления 3D окном ###
        ####################################

        # Создание начальной поверхности
        create_surface_with_polygons()
        create_custom_grid()

        # Встраивание графика в окно Tkinter
        canvas = FigureCanvasTkAgg(fig, master=graph_frame)
        canvas.draw()
        canvas_widget = canvas.get_tk_widget()
        canvas_widget.pack(fill='both', expand=True)

        # Кнопка сброса вида
        control_frame = ttk.Frame(graph_frame)
        control_frame.pack(side='bottom', fill='x', pady=5)

        ttk.Button(control_frame, text="↺ Сброс", command=reset_view).pack(side='left', padx=2)

        # Привязка событий мыши к канвасу
        # Левая кнопка - перемещение
        canvas_widget.bind("<ButtonPress-1>", start_pan)
        canvas_widget.bind("<B1-Motion>", pan_with_mouse)
        canvas_widget.bind("<ButtonRelease-1>", stop_mouse_action)

        # Правая кнопка - вращение
        canvas_widget.bind("<ButtonPress-3>", start_rotate)
        canvas_widget.bind("<B3-Motion>", rotate_with_mouse)
        canvas_widget.bind("<ButtonRelease-3>", stop_mouse_action)

        # Колесико мыши - зум (для Windows)
        canvas_widget.bind("<MouseWheel>", zoom_with_mouse)


        #################################
        ### ПРАВАЯ ПАНЕЛЬ С ВИДЖЕТАМИ ###
        #################################

        # Кнопка скрытия/показа панели управления
        panel_visible = tk.BooleanVar(value=True)

        def toggle_control_panel():
            if panel_visible.get():
                # Скрываем правую панель
                right_container.pack_forget()
                panel_visible.set(False)
                toggle_btn.config(text="◀ Показать панель")
            else:
                # Показываем правую панель
                right_container.pack(side='right', fill='y', padx=(10, 0))
                panel_visible.set(True)
                toggle_btn.config(text="▶ Скрыть панель")

        toggle_btn = ttk.Button(control_frame, text="▶ Скрыть панель", command=toggle_control_panel)
        toggle_btn.pack(side='right', padx=2)

        # Чекбокс для скрытия сетки
        hide_grid_checkbox = ttk.Checkbutton(widget_frame, text="Скрыть полигональную сетку",
                                             variable=hide_polgrid_var,
                                             command=toggle_polgrid)
        hide_grid_checkbox.pack(anchor='w', pady=(0, 10))

        # Чекбокс для реальных пропорций
        real_proportions_checkbox = ttk.Checkbutton(
            widget_frame,
            text="Реальные пропорции фигуры",
            variable=real_proportions_var,
            command=toggle_real_proportions
        )
        real_proportions_checkbox.pack(anchor='w', pady=(0, 10))

        ### Секция шаг сетки
        # Переменная для отслеживания состояния секции
        grid_section_visible = tk.BooleanVar(value=False)

        # Заголовок секции с кнопкой сворачивания
        grid_section_header = ttk.Frame(widget_frame)
        grid_section_header.pack(fill='x', pady=(5, 0))

        ttk.Label(grid_section_header, text="Шаг сетки", font=('Arial', 10, 'bold')).pack(side='left')

        toggle_grid_btn = ttk.Button(
            grid_section_header,
            text="▶",
            width=3,
            command=lambda: toggle_grid_section()
        )
        toggle_grid_btn.pack(side='right')

        # Основной фрейм секции (будет скрываться/показываться)
        grid_step_frame = ttk.LabelFrame(widget_frame, padding=5)

        # показать кастомную сетку:
        grid_checkbox2 = ttk.Checkbutton(grid_step_frame, text="Показать кастомную сетку",
                                         variable=grid_enabled,
                                         command=toggle_custom_grid)
        grid_checkbox2.pack(anchor='w', pady=(0, 10))

        # Шаг по X
        x_frame = ttk.Frame(grid_step_frame)
        x_frame.pack(fill='x', pady=2)
        ttk.Label(x_frame, foreground="red", text="X шаг:").pack(side='left')
        x_step_entry = ttk.Entry(x_frame, textvariable=grid_step_x, width=10)
        x_step_entry.pack(side='right')
        x_step_entry.bind('<Key>', validate_positive_key)
        x_step_entry.bind('<FocusOut>', lambda e: validate_positive_focus_out(e, grid_step_x))
        x_step_entry.bind('<Return>', lambda e: update_grid_with_step(e, grid_step_x))

        # Шаг по Y
        y_frame = ttk.Frame(grid_step_frame)
        y_frame.pack(fill='x', pady=2)
        ttk.Label(y_frame, foreground="green", text="Y шаг:").pack(side='left')
        y_step_entry = ttk.Entry(y_frame, textvariable=grid_step_y, width=10)
        y_step_entry.pack(side='right')
        y_step_entry.bind('<Key>', validate_positive_key)
        y_step_entry.bind('<FocusOut>', lambda e: validate_positive_focus_out(e, grid_step_y))
        y_step_entry.bind('<Return>', lambda e: update_grid_with_step(e, grid_step_y))

        # Шаг по Z
        z_frame = ttk.Frame(grid_step_frame)
        z_frame.pack(fill='x', pady=2)
        ttk.Label(z_frame, foreground="blue", text="Z шаг:").pack(side='left')
        z_step_entry = ttk.Entry(z_frame, textvariable=grid_step_z, width=10)
        z_step_entry.pack(side='right')
        z_step_entry.bind('<Key>', validate_positive_key)
        z_step_entry.bind('<FocusOut>', lambda e: validate_positive_focus_out(e, grid_step_z))
        z_step_entry.bind('<Return>', lambda e: update_grid_with_step(e, grid_step_z))

        # Кнопка применения
        apply_btn = ttk.Button(grid_step_frame, text="Применить", command=update_grid_with_step)
        apply_btn.pack(pady=5)

        # Функция для сворачивания/разворачивания секции
        def toggle_grid_section():
            nonlocal grid_section_visible
            if grid_section_visible.get():
                grid_step_frame.pack_forget()
                toggle_grid_btn.config(text="▶")
                grid_section_visible.set(False)
            else:
                grid_step_frame.pack(fill='x', pady=5, after=grid_section_header)
                toggle_grid_btn.config(text="▼")
                grid_section_visible.set(True)

        ### Секция: Виды камеры
        # Переменная для отслеживания состояния секции
        view_section_visible = tk.BooleanVar(value=False)

        # Заголовок секции с кнопкой сворачивания
        view_section_header = ttk.Frame(widget_frame)
        view_section_header.pack(fill='x', pady=(5, 0))

        ttk.Label(view_section_header, text="Виды камеры", font=('Arial', 10, 'bold')).pack(side='left')

        toggle_view_btn = ttk.Button(
            view_section_header,
            text="▶",
            width=3,
            command=lambda: toggle_view_section()
        )
        toggle_view_btn.pack(side='right')

        # Основной фрейм секции (будет скрываться/показываться)
        view_frame = ttk.LabelFrame(widget_frame, padding=10)

        # Предустановленные виды камеры
        # Формат: (elev, azim, текст кнопки, ряд, группа)
        camera_presets = [
            # Фронтальные виды (6 сторон)
            (0, 0, "Спереди", 0, "front"),
            (0, 180, "Сзади", 0, "front"),
            (0, -90, "Слева", 1, "front"),
            (0, 90, "Справа", 1, "front"),
            (90, 0, "Сверху", 2, "front"),
            (-90, 0, "Снизу", 2, "front"),

            # Угловые виды (8 углов)
            (45, 45, "Угол 1\n(правый-верх)", 0, "iso"),
            (45, 135, "Угол 2\n(левый-верх)", 0, "iso"),
            (45, 225, "Угол 3\n(левый-задний-верх)", 1, "iso"),
            (45, 315, "Угол 4\n(правый-задний-верх)", 1, "iso"),
            (-45, 45, "Угол 5\n(правый-низ)", 2, "iso"),
            (-45, 135, "Угол 6\n(левый-низ)", 2, "iso"),
            (-45, 225, "Угол 7\n(правый-задний-низ)", 3, "iso"),
            (-45, 315, "Угол 8\n(левый-задний-низ)", 3, "iso"),
        ]

        # Фрейм для фронтальных видов (6 сторон)
        front_frame = ttk.LabelFrame(view_frame, text="Фронтальные виды", padding=5)
        front_frame.pack(fill='x', pady=5)

        # Создаем ряды для фронтальных видов
        front_rows = [ttk.Frame(front_frame) for _ in range(3)]
        for row in front_rows:
            row.pack(fill='x', pady=2)

        # Заполняем фронтальные виды
        front_presets = [p for p in camera_presets if p[4] == "front"]  # Исправлено: p[4] вместо p[3]
        for elev, azim, text, row_idx, _ in front_presets:
            btn = ttk.Button(front_rows[row_idx], text=text,
                             command=lambda e=elev, a=azim: set_camera_view(e, a),
                             width=10)
            btn.pack(side='left', padx=2, expand=True)

        # Фрейм для угловых видов (8 углов)
        iso_frame = ttk.LabelFrame(view_frame, text="Угловые виды (8 углов)", padding=5)
        iso_frame.pack(fill='x', pady=5)

        # Создаем ряды для угловых видов
        iso_rows = [ttk.Frame(iso_frame) for _ in range(4)]
        for row in iso_rows:
            row.pack(fill='x', pady=2)

        # Заполняем угловые виды
        iso_presets = [p for p in camera_presets if p[4] == "iso"]  # Исправлено: p[4] вместо p[3]
        for elev, azim, text, row_idx, _ in iso_presets:
            btn = ttk.Button(iso_rows[row_idx], text=text,
                             command=lambda e=elev, a=azim: set_camera_view(e, a),
                             width=10)
            btn.pack(side='left', padx=2, expand=True)

        # Функция для сворачивания/разворачивания секции
        def toggle_view_section():
            nonlocal view_section_visible
            if view_section_visible.get():
                view_frame.pack_forget()
                toggle_view_btn.config(text="▶")
                view_section_visible.set(False)
            else:
                view_frame.pack(fill='x', pady=(0, 15), after=view_section_header)
                toggle_view_btn.config(text="▼")
                view_section_visible.set(True)

        ### Секция: Палитра
        # Переменная для отслеживания состояния секции
        palette_section_visible = tk.BooleanVar(value=False)

        # Заголовок секции с кнопкой сворачивания
        palette_section_header = ttk.Frame(widget_frame)
        palette_section_header.pack(fill='x', pady=(5, 0))

        ttk.Label(palette_section_header, text="Цветовая палитра", font=('Arial', 10, 'bold')).pack(side='left')

        toggle_palette_btn = ttk.Button(
            palette_section_header,
            text="▶",
            width=3,
            command=lambda: toggle_palette_section()
        )
        toggle_palette_btn.pack(side='right')

        # Основной фрейм секции (будет скрываться/показываться)
        colormap_frame = ttk.LabelFrame(widget_frame, padding=10)

        # Выпадающий список
        ttk.Label(colormap_frame, text="Выбрать:").pack(anchor='w')
        selected_cmap = tk.StringVar(value="viridis")
        cmap_menu = ttk.OptionMenu(colormap_frame, selected_cmap, "viridis", *available_colormaps)
        cmap_menu.pack(fill='x', pady=5)

        # Подпись над превью
        ttk.Label(colormap_frame, text="Превью:", anchor='w').pack(anchor='w', pady=(5, 2))

        # Превью
        preview_container = ttk.Frame(colormap_frame)
        preview_container.pack(fill='x', pady=5)

        preview_fig = Figure(figsize=(2, 0.5), dpi=80)
        preview_ax = preview_fig.add_subplot(111)
        gradient = np.linspace(0, 1, 256).reshape(1, -1)
        preview_img = preview_ax.imshow(gradient, aspect='auto', cmap='viridis')
        preview_ax.set_xticks([])
        preview_ax.set_yticks([])
        preview_ax.set_frame_on(False)

        preview_canvas = FigureCanvasTkAgg(preview_fig, master=preview_container)
        preview_canvas.draw()
        preview_canvas.get_tk_widget().pack(side='left', fill='x', expand=True, padx=5)

        selected_cmap.trace_add('write', change_colormap)

        # Функция для сворачивания/разворачивания секции
        def toggle_palette_section():
            nonlocal palette_section_visible
            if palette_section_visible.get():
                colormap_frame.pack_forget()
                toggle_palette_btn.config(text="▶")
                palette_section_visible.set(False)
            else:
                colormap_frame.pack(fill='x', pady=(0, 15), after=palette_section_header)
                toggle_palette_btn.config(text="▼")
                palette_section_visible.set(True)

        ### Секция прозрачность
        # Переменная для отслеживания состояния секции
        alpha_section_visible = tk.BooleanVar(value=False)

        # Заголовок секции с кнопкой сворачивания
        alpha_section_header = ttk.Frame(widget_frame)
        alpha_section_header.pack(fill='x', pady=(5, 0))

        ttk.Label(alpha_section_header, text="Прозрачность", font=('Arial', 10, 'bold')).pack(side='left')

        toggle_alpha_btn = ttk.Button(
            alpha_section_header,
            text="▶",
            width=3,
            command=lambda: toggle_alpha_section()
        )
        toggle_alpha_btn.pack(side='right')

        # Основной фрейм секции (будет скрываться/показываться)
        frame_alpha = ttk.LabelFrame(widget_frame, padding=10)

        # ========== ЛОГИКА ПРОЗРАЧНОСТИ ==========

        # Ползунок 1: Основной (прозрачность поверхности ИЛИ прозрачность вне коробки)
        alpha_main_frame = ttk.Frame(frame_alpha)
        alpha_main_frame.pack(fill='x', pady=5)

        alpha_main_label = tk.Label(alpha_main_frame, text="Прозрачность поверхности:", anchor='w')
        alpha_main_label.pack(fill='x')

        alpha_main_scale = tk.Scale(alpha_main_frame, from_=0.0, to=1.0, variable=alpha1,
                                    orient='horizontal', resolution=0.01, length=200,
                                    command=lambda x: update_alpha())
        alpha_main_scale.bind('<ButtonRelease-1>', update_scene)
        alpha_main_scale.pack(fill='x')

        # Ползунок 2: Для разреза (Перед плоскостью) ИЛИ для коробки (прозрачность плоскостей в коробке)
        alpha_secondary_frame = ttk.Frame(frame_alpha)
        # НЕ ПАКУЕМ - будет показан при включении разреза ИЛИ режима коробки

        alpha_secondary_label = tk.Label(alpha_secondary_frame, text="", anchor='w')  # Текст будет меняться
        alpha_secondary_label.pack(fill='x')

        alpha_secondary_scale = tk.Scale(alpha_secondary_frame, from_=0.0, to=1.0, variable=alpha2,
                                         orient='horizontal', resolution=0.01, length=200,
                                         command=lambda x: update_alpha())
        alpha_secondary_scale.bind('<ButtonRelease-1>', update_scene)
        alpha_secondary_scale.pack(fill='x')

        # Функция для обновления текста и видимости ползунков
        def update_alpha_ui():
            """Обновляет интерфейс прозрачности в зависимости от режима"""
            if box_mode_var.get():
                # РЕЖИМ КОРОБКИ АКТИВЕН
                alpha_main_label.config(text="Прозрачность фигуры внутри коробки:")
                alpha_secondary_label.config(text="Прозрачность фигуры вне коробки:")
                # Показываем второй ползунок, если скрыт
                if not alpha_secondary_frame.winfo_ismapped():
                    alpha_secondary_frame.pack(fill='x', pady=5)
            elif cut_var.get():
                # РЕЖИМ РАЗРЕЗА АКТИВЕН
                alpha_main_label.config(text="За плоскостью:")
                alpha_secondary_label.config(text="Перед плоскостью:")
                # Показываем второй ползунок, если скрыт
                if not alpha_secondary_frame.winfo_ismapped():
                    alpha_secondary_frame.pack(fill='x', pady=5)
            else:
                # НИЧЕГО НЕ АКТИВНО
                alpha_main_label.config(text="Прозрачность поверхности:")
                # Скрываем второй ползунок
                if alpha_secondary_frame.winfo_ismapped():
                    alpha_secondary_frame.pack_forget()

        # Функция для сворачивания/разворачивания секции
        def toggle_alpha_section():
            nonlocal alpha_section_visible
            if alpha_section_visible.get():
                frame_alpha.pack_forget()
                toggle_alpha_btn.config(text="▶")
                alpha_section_visible.set(False)
            else:
                frame_alpha.pack(fill='x', pady=(0, 15), after=alpha_section_header)
                toggle_alpha_btn.config(text="▼")
                alpha_section_visible.set(True)

        # Инициализация
        update_alpha_ui()
        # Функция для добавления ползунка прозрачности коробки

        # Функция для сворачивания/разворачивания секции
        def toggle_alpha_section():
            nonlocal alpha_section_visible
            if alpha_section_visible.get():
                frame_alpha.pack_forget()
                toggle_alpha_btn.config(text="▶")
                alpha_section_visible.set(False)
            else:
                frame_alpha.pack(fill='x', pady=(0, 15), after=alpha_section_header)
                toggle_alpha_btn.config(text="▼")
                alpha_section_visible.set(True)

        # Инициализация
        update_alpha_ui()

        # Функция для сворачивания/разворачивания секции
        def toggle_alpha_section():
            nonlocal alpha_section_visible
            if alpha_section_visible.get():
                frame_alpha.pack_forget()
                toggle_alpha_btn.config(text="▶")
                alpha_section_visible.set(False)
            else:
                frame_alpha.pack(fill='x', pady=(0, 15), after=alpha_section_header)
                toggle_alpha_btn.config(text="▼")
                alpha_section_visible.set(True)

        # Инициализация
        update_alpha_ui()

        ### Секция: Плоскость разреза
        # Переменная для отслеживания состояния основной секции
        plane_section_visible = tk.BooleanVar(value=False)

        # Переменные для подсекций
        point_subsection_visible = tk.BooleanVar(value=True)
        rotation_subsection_visible = tk.BooleanVar(value=True)

        # Заголовок основной секции с кнопкой сворачивания
        plane_section_header = ttk.Frame(widget_frame)
        plane_section_header.pack(fill='x', pady=(5, 0))

        ttk.Label(plane_section_header, text="Плоскость разреза", font=('Arial', 10, 'bold')).pack(side='left')

        toggle_plane_btn = ttk.Button(
            plane_section_header,
            text="▶",
            width=3,
            command=lambda: toggle_plane_section()
        )
        toggle_plane_btn.pack(side='right')

        # Основной фрейм секции
        cut_frame = ttk.LabelFrame(widget_frame, padding=10)
        # НЕ ПАКУЕМ - скрыто по умолчанию

        # Чекбокс для включения/выключения плоскости
        cut_checkbox = ttk.Checkbutton(cut_frame, text="Создать разрез",
                                       variable=cut_var,
                                       command=on_cut_checkbox_changed)
        cut_checkbox.pack(anchor='w', pady=(0, 10))

        # Чекбокс для скрытия плоскости
        hide_plane_checkbox = ttk.Checkbutton(cut_frame, text="Скрыть плоскость",
                                              variable=hide_plane_var,
                                              command=on_hide_plane_changed)
        hide_plane_checkbox.pack(anchor='w', pady=(0, 10))

        # Отображение параметров плоскости
        point_label = ttk.Label(cut_frame,
                                text=f"Точка: ({plane_point[0]:.1f}, {plane_point[1]:.1f}, {plane_point[2]:.1f})")
        point_label.pack(anchor='w', pady=2)

        normal_label = ttk.Label(cut_frame,
                                 text=f"Нормаль: ({plane_normal[0]:.3f}, {plane_normal[1]:.3f}, {plane_normal[2]:.3f})")
        normal_label.pack(anchor='w', pady=2)

        # Кнопка выбора цвета
        color_frame = ttk.Frame(cut_frame)
        color_frame.pack(fill='x', pady=5)
        ttk.Label(color_frame, text="Цвет плоскости:").pack(side='left', padx=(0, 10))
        color_button = tk.Button(color_frame, bg=plane_color, width=10, command=choose_plane_color)
        color_button.pack(side='left')

        # --- Подсекция: Смещение начальной точки ---
        # Заголовок подсекции
        point_subsection_header = ttk.Frame(cut_frame)
        point_subsection_header.pack(fill='x', pady=(5, 0))

        ttk.Label(point_subsection_header, text="Смещение точки плоскости (шаг = 1/20 сетки)",
                  font=('Arial', 9, 'bold')).pack(side='left')

        toggle_point_btn = ttk.Button(
            point_subsection_header,
            text="▼",
            width=2,
            command=lambda: toggle_point_subsection()
        )
        toggle_point_btn.pack(side='right')

        # Фрейм подсекции
        point_offset_frame = ttk.Frame(cut_frame)
        point_offset_frame.pack(fill='x', pady=5)

        # Функция создания поля ввода с валидацией и заменой запятой на лету
        def make_point_entry(parent, default="0.0", width=8):
            entry = tk.Entry(parent, width=width, validate='key', validatecommand=(validate_cmd, '%P'))
            entry.insert(0, default)

            # Замена запятой на точку при вводе (на лету)
            def on_key_release(event):
                value = entry.get()
                if ',' in value:
                    # Сохраняем позицию курсора
                    cursor_pos = entry.index(tk.INSERT)
                    # Заменяем запятую на точку
                    new_value = value.replace(',', '.')
                    entry.delete(0, tk.END)
                    entry.insert(0, new_value)
                    # Восстанавливаем позицию курсора
                    try:
                        entry.icursor(cursor_pos)
                    except:
                        entry.icursor(tk.END)

            # Замена запятой на точку при потере фокуса (дубль на всякий случай)
            def on_focus_out(event):
                value = entry.get()
                if ',' in value:
                    entry.delete(0, tk.END)
                    entry.insert(0, value.replace(',', '.'))

            entry.bind('<KeyRelease>', on_key_release)
            entry.bind('<FocusOut>', on_focus_out)
            return entry

        # Смещение по X
        point_x_frame = ttk.Frame(point_offset_frame)
        point_x_frame.pack(fill='x', pady=2)
        ttk.Label(point_x_frame, text="Ось X:").pack(side='left', padx=(0, 10))
        ttk.Button(point_x_frame, text="-",
                   command=lambda: move_point('x', 'minus'), width=8).pack(side='left', padx=2)
        point_x_entry = make_point_entry(point_x_frame, "0.0", 8)
        point_x_entry.pack(side='left', padx=5)
        point_x_entry.bind('<Return>', lambda e: update_point_value('x'))
        point_x_entry.bind('<FocusOut>', lambda e: update_point_value('x'))
        ttk.Button(point_x_frame, text="+",
                   command=lambda: move_point('x', 'plus'), width=8).pack(side='left', padx=2)

        # Смещение по Y
        point_y_frame = ttk.Frame(point_offset_frame)
        point_y_frame.pack(fill='x', pady=2)
        ttk.Label(point_y_frame, text="Ось Y:").pack(side='left', padx=(0, 10))
        ttk.Button(point_y_frame, text="-",
                   command=lambda: move_point('y', 'minus'), width=8).pack(side='left', padx=2)
        point_y_entry = make_point_entry(point_y_frame, "0.0", 8)
        point_y_entry.pack(side='left', padx=5)
        point_y_entry.bind('<Return>', lambda e: update_point_value('y'))
        point_y_entry.bind('<FocusOut>', lambda e: update_point_value('y'))
        ttk.Button(point_y_frame, text="+",
                   command=lambda: move_point('y', 'plus'), width=8).pack(side='left', padx=2)

        # Смещение по Z
        point_z_frame = ttk.Frame(point_offset_frame)
        point_z_frame.pack(fill='x', pady=2)
        ttk.Label(point_z_frame, text="Ось Z:").pack(side='left', padx=(0, 10))
        ttk.Button(point_z_frame, text="-",
                   command=lambda: move_point('z', 'minus'), width=8).pack(side='left', padx=2)
        point_z_entry = make_point_entry(point_z_frame, "0.0", 8)
        point_z_entry.pack(side='left', padx=5)
        point_z_entry.bind('<Return>', lambda e: update_point_value('z'))
        point_z_entry.bind('<FocusOut>', lambda e: update_point_value('z'))
        ttk.Button(point_z_frame, text="+",
                   command=lambda: move_point('z', 'plus'), width=8).pack(side='left', padx=2)

        ### Элементы управления для вращения нормали ###

        # 2.1 Переменные для управления
        rotation_angle_var = tk.DoubleVar(value=15.0)
        use_radians_var = tk.BooleanVar(value=False)
        selected_plane_var = tk.StringVar(value="XY")

        # 2.2 Подсекция вращения нормали
        rotation_subsection_header = ttk.Frame(cut_frame)
        rotation_subsection_header.pack(fill='x', pady=(5, 0))

        ttk.Label(rotation_subsection_header, text="Вращение нормали",
                  font=('Arial', 9, 'bold')).pack(side='left')

        toggle_rotation_btn = ttk.Button(
            rotation_subsection_header,
            text="▼",
            width=2,
            command=lambda: toggle_rotation_subsection()
        )
        toggle_rotation_btn.pack(side='right')

        # 2.3 Фрейм подсекции
        rotation_frame = ttk.Frame(cut_frame)
        rotation_frame.pack(fill='x', pady=5)

        # 2.4 Выбор базовой плоскости
        plane_select_frame = ttk.Frame(rotation_frame)
        plane_select_frame.pack(fill='x', pady=5)

        ttk.Label(plane_select_frame, text="Базовая плоскость:", width=15).pack(side='left', padx=5)

        plane_combo = ttk.Combobox(plane_select_frame, textvariable=selected_plane_var,
                                   values=["XY", "XZ", "YZ"], state="readonly", width=10)
        plane_combo.pack(side='left', padx=5)
        plane_combo.bind('<<ComboboxSelected>>', change_base_plane)

        ttk.Button(plane_select_frame, text="⟳ Сброс", command=reset_normal, width=8).pack(side='left', padx=5)

        # 2.5 Угол поворота (с нормализацией)
        angle_frame = ttk.Frame(rotation_frame)
        angle_frame.pack(fill='x', pady=5)

        ttk.Label(angle_frame, text="Угол поворота:", width=15).pack(side='left', padx=5)

        angle_entry_var = tk.StringVar(value="15.0000")

        angle_entry = ttk.Entry(angle_frame, textvariable=angle_entry_var, width=12)
        angle_entry.pack(side='left', padx=5)

        # Привязываем события
        angle_entry.bind('<FocusOut>', lambda e: validate_positive_focus_out(e, rotation_angle_var))
        angle_entry.bind('<Return>', lambda e: on_angle_enter(e, rotation_angle_var))
        angle_entry.bind('<FocusIn>', on_angle_focus_in)
        angle_entry.bind('<Key>', validate_positive_key)
        angle_entry.bind('<KeyRelease>', on_angle_key_release)
        angle_entry.bind('<Control-v>', on_angle_paste)
        angle_entry.bind('<Control-V>', on_angle_paste)

        # Единицы измерения
        angle_units_label = ttk.Label(angle_frame, text="град", width=6)
        angle_units_label.pack(side='left', padx=2)

        # Чекбокс для переключения единиц
        units_check = ttk.Checkbutton(angle_frame, text="Радианы",
                                      variable=use_radians_var,
                                      command=toggle_units)
        units_check.pack(side='left', padx=10)

        # 2.6 Кнопки вращения для осей (динамически изменяются при смене плоскости)
        axes_frame = ttk.LabelFrame(rotation_frame, text="Выберите ось вращения", padding=10)
        axes_frame.pack(fill='x', pady=10)

        # Функция обновления отображения кнопок при смене плоскости
        def update_axes_buttons(*args):
            """Обновляет отображение кнопок в зависимости от выбранной плоскости"""
            plane = selected_plane_var.get()

            # Очищаем фрейм
            for widget in axes_frame.winfo_children():
                widget.destroy()

            global btn_x_cw, btn_x_ccw, btn_y_cw, btn_y_ccw, btn_z_cw, btn_z_ccw

            if plane == 'XY':
                # Кнопка для оси X
                btn_x_frame = ttk.Frame(axes_frame)
                btn_x_frame.pack(fill='x', pady=5)
                ttk.Label(btn_x_frame, text="Вокруг оси X:", width=15).pack(side='left', padx=5)
                btn_x_cw = ttk.Button(btn_x_frame, text="↻ По часовой",
                                      command=lambda: rotate_normal('XY', 'x', 'cw'), width=15)
                btn_x_cw.pack(side='left', padx=2)
                btn_x_ccw = ttk.Button(btn_x_frame, text="↺ Против часовой",
                                       command=lambda: rotate_normal('XY', 'x', 'ccw'), width=15)
                btn_x_ccw.pack(side='left', padx=2)

                # Кнопка для оси Y
                btn_y_frame = ttk.Frame(axes_frame)
                btn_y_frame.pack(fill='x', pady=5)
                ttk.Label(btn_y_frame, text="Вокруг оси Y:", width=15).pack(side='left', padx=5)
                btn_y_cw = ttk.Button(btn_y_frame, text="↻ По часовой",
                                      command=lambda: rotate_normal('XY', 'y', 'cw'), width=15)
                btn_y_cw.pack(side='left', padx=2)
                btn_y_ccw = ttk.Button(btn_y_frame, text="↺ Против часовой",
                                       command=lambda: rotate_normal('XY', 'y', 'ccw'), width=15)
                btn_y_ccw.pack(side='left', padx=2)

            elif plane == 'XZ':
                # Кнопка для оси X
                btn_x_frame = ttk.Frame(axes_frame)
                btn_x_frame.pack(fill='x', pady=5)
                ttk.Label(btn_x_frame, text="Вокруг оси X:", width=15).pack(side='left', padx=5)
                btn_x_cw = ttk.Button(btn_x_frame, text="↻ По часовой",
                                      command=lambda: rotate_normal('XZ', 'x', 'cw'), width=15)
                btn_x_cw.pack(side='left', padx=2)
                btn_x_ccw = ttk.Button(btn_x_frame, text="↺ Против часовой",
                                       command=lambda: rotate_normal('XZ', 'x', 'ccw'), width=15)
                btn_x_ccw.pack(side='left', padx=2)

                # Кнопка для оси Z
                btn_z_frame = ttk.Frame(axes_frame)
                btn_z_frame.pack(fill='x', pady=5)
                ttk.Label(btn_z_frame, text="Вокруг оси Z:", width=15).pack(side='left', padx=5)
                btn_z_cw = ttk.Button(btn_z_frame, text="↻ По часовой",
                                      command=lambda: rotate_normal('XZ', 'z', 'cw'), width=15)
                btn_z_cw.pack(side='left', padx=2)
                btn_z_ccw = ttk.Button(btn_z_frame, text="↺ Против часовой",
                                       command=lambda: rotate_normal('XZ', 'z', 'ccw'), width=15)
                btn_z_ccw.pack(side='left', padx=2)

            elif plane == 'YZ':
                # Кнопка для оси Y
                btn_y_frame = ttk.Frame(axes_frame)
                btn_y_frame.pack(fill='x', pady=5)
                ttk.Label(btn_y_frame, text="Вокруг оси Y:", width=15).pack(side='left', padx=5)
                btn_y_cw = ttk.Button(btn_y_frame, text="↻ По часовой",
                                      command=lambda: rotate_normal('YZ', 'y', 'cw'), width=15)
                btn_y_cw.pack(side='left', padx=2)
                btn_y_ccw = ttk.Button(btn_y_frame, text="↺ Против часовой",
                                       command=lambda: rotate_normal('YZ', 'y', 'ccw'), width=15)
                btn_y_ccw.pack(side='left', padx=2)

                # Кнопка для оси Z
                btn_z_frame = ttk.Frame(axes_frame)
                btn_z_frame.pack(fill='x', pady=5)
                ttk.Label(btn_z_frame, text="Вокруг оси Z:", width=15).pack(side='left', padx=5)
                btn_z_cw = ttk.Button(btn_z_frame, text="↻ По часовой",
                                      command=lambda: rotate_normal('YZ', 'z', 'cw'), width=15)
                btn_z_cw.pack(side='left', padx=2)
                btn_z_ccw = ttk.Button(btn_z_frame, text="↺ Против часовой",
                                       command=lambda: rotate_normal('YZ', 'z', 'ccw'), width=15)
                btn_z_ccw.pack(side='left', padx=2)

        # Привязываем обновление кнопок к смене плоскости
        selected_plane_var.trace_add('write', update_axes_buttons)

        # Статус блокировки
        lock_status_label = ttk.Label(rotation_frame, text="Обе оси доступны",
                                      foreground="green", font=('Arial', 9))
        lock_status_label.pack(pady=5)

        # 2.7 Отображение текущих углов нормали
        angles_info_frame = ttk.LabelFrame(rotation_frame, text="Текущие углы нормали", padding=5)
        angles_info_frame.pack(fill='x', pady=10)

        angles_display_frame = ttk.Frame(angles_info_frame)
        angles_display_frame.pack(fill='x')

        ttk.Label(angles_display_frame, text="X:", font=('Arial', 9, 'bold')).grid(row=0, column=0, padx=5, pady=2)
        angle_x_label = ttk.Label(angles_display_frame, text="0.0", width=10, anchor='center',
                                  relief='sunken', background='white')
        angle_x_label.grid(row=0, column=1, padx=5, pady=2)

        ttk.Label(angles_display_frame, text="Y:", font=('Arial', 9, 'bold')).grid(row=0, column=2, padx=5, pady=2)
        angle_y_label = ttk.Label(angles_display_frame, text="90.0", width=10, anchor='center',
                                  relief='sunken', background='white')
        angle_y_label.grid(row=0, column=3, padx=5, pady=2)

        ttk.Label(angles_display_frame, text="Z:", font=('Arial', 9, 'bold')).grid(row=0, column=4, padx=5, pady=2)
        angle_z_label = ttk.Label(angles_display_frame, text="90.0", width=10, anchor='center',
                                  relief='sunken', background='white')
        angle_z_label.grid(row=0, column=5, padx=5, pady=2)

        # 2.8 Инициализация начальных значений
        update_axes_buttons()
        reset_normal()

        # Кнопка для отображения информации о плоскости
        show_plane_frame = ttk.Frame(cut_frame)
        show_plane_frame.pack(fill='x', pady=5)
        ttk.Button(show_plane_frame, text="📐 Показать отображение на плоскости", command=show_plane_bounds).pack(fill='x')

        # Кнопка сброса плоскости
        reset_button_frame = ttk.Frame(cut_frame)
        reset_button_frame.pack(fill='x', pady=5)
        ttk.Button(reset_button_frame, text="Сброс плоскости", command=reset_plane).pack(fill='x')

        # ==================== РЕЖИМ КОРОБКИ ====================

        # Разделитель
        ttk.Separator(cut_frame, orient='horizontal').pack(fill='x', pady=10)

        # Функция для обновления видимости элементов коробки
        # Функция для обновления видимости элементов коробки
        def update_box_ui():
            """Обновляет интерфейс режима коробки"""
            if box_mode_var.get():
                # Показываем контейнер коробки
                box_controls_frame.pack(fill='x', pady=5, after=box_mode_checkbox)
                # Показываем все виджеты внутри (включая чекбокс)
                for widget in box_control_widgets:
                    widget.pack(fill='x', pady=5)

                # Устанавливаем прозрачность для режима коробки
                alpha1.set(0.25)  # Внутри коробки
                alpha2.set(0.75)  # Снаружи коробки

                # Обновляем UI прозрачности
                update_alpha_ui()

                # Отключаем чекбокс разреза
                cut_checkbox.config(state='disabled')
                if cut_var.get():
                    cut_var.set(False)
                    on_cut_checkbox_changed()

                # Сбрасываем чекбокс скрытия при включении режима
                hide_box_planes_var.set(False)

                # Создаем плоскости
                create_box_planes()
                update_scene()
            else:
                # Скрываем контейнер коробки
                box_controls_frame.pack_forget()
                # Очищаем содержимое
                for widget in box_control_widgets:
                    widget.pack_forget()

                # Возвращаем стандартную прозрачность
                alpha1.set(0.75)
                alpha2.set(0.75)

                update_alpha_ui()
                cut_checkbox.config(state='normal')
                remove_box_planes()
                update_scene()

        # Чекбокс режима коробки
        box_mode_checkbox = ttk.Checkbutton(
            cut_frame,
            text="Режим коробки",
            variable=box_mode_var,
            command=update_box_ui  # Теперь вызывает функцию обновления
        )
        box_mode_checkbox.pack(anchor='w', pady=5)

        # Чекбокс для скрытия плоскостей коробки
        hide_box_planes_checkbox = ttk.Checkbutton(
            cut_frame,
            text="Скрыть плоскости коробки",
            variable=hide_box_planes_var,
            command=lambda: update_box_planes_visibility()
        )
        hide_box_planes_checkbox.pack(anchor='w', pady=5)

        # Фрейм для элементов управления коробкой (будет показываться/скрываться)
        box_controls_frame = ttk.Frame(cut_frame)

        # --- Выбор грани ---
        face_select_frame = ttk.LabelFrame(box_controls_frame, text="Выбор грани", padding=5)
        face_select_frame.pack(fill='x', pady=5)

        # Комбобокс выбора грани
        face_combo = ttk.Combobox(
            face_select_frame,
            textvariable=selected_face_var,
            values=list(face_colors.keys()),
            state="readonly"
        )
        face_combo.pack(fill='x', pady=5)


        # Метка для отображения цвета выбранной грани
        face_color_preview = tk.Label(face_select_frame, text="██████████", font=('Arial', 12))
        face_color_preview.pack(pady=2)

        # Функция обновления цвета предпросмотра
        def update_face_color_preview(*args):
            color = face_colors.get(selected_face_var.get(), '#000000')
            face_color_preview.config(fg=color)

        selected_face_var.trace_add('write', update_face_color_preview)
        update_face_color_preview()

        # --- Смещение грани ---
        offset_frame = ttk.LabelFrame(box_controls_frame, text="Смещение грани", padding=5)
        offset_frame.pack(fill='x', pady=5)

        offset_control_frame = ttk.Frame(offset_frame)
        offset_control_frame.pack(fill='x', pady=5)

        # Кнопка "-"
        btn_decrement = ttk.Button(offset_control_frame, text="-", width=5)
        btn_decrement.pack(side='left', padx=2)

        # Поле ввода смещения
        box_offset_entry = ttk.Entry(offset_control_frame, textvariable=box_offset_var, width=15)
        box_offset_entry.pack(side='left', padx=5)

        # Кнопка "+"
        btn_increment = ttk.Button(offset_control_frame, text="+", width=5)
        btn_increment.pack(side='left', padx=2)

        btn_decrement.config(command=decrement_box_offset)
        btn_increment.config(command=increment_box_offset)

        # Информационная метка о шаге
        step_label = ttk.Label(offset_frame, text=f"Шаг: X={x_shag:.3f}, Y={y_shag:.3f}, Z={z_shag:.3f}",
                               font=('Arial', 8))
        step_label.pack(pady=2)

        def on_box_offset_change(event=None):
            """Обработчик изменения значения"""
            try:
                face_name = selected_face_var.get()
                current_text = box_offset_entry.get().strip()

                # Проверка на пустоту или просто минус
                if current_text == "" or current_text == "-":
                    return  # Ничего не делаем, ждем продолжения ввода

                new_value = float(current_text.replace(',', '.'))
                box_offset_var.set(new_value)
                update_box_plane_offset()
            except ValueError:
                # Восстанавливаем значение только при явной ошибке
                face_name = selected_face_var.get()
                box_offset_entry.delete(0, tk.END)
                box_offset_entry.insert(0, f"{face_offsets[face_name]:.4f}")

        # Привязываем события к полю ввода
        box_offset_entry.bind('<Return>', on_box_offset_change)
        box_offset_entry.bind('<FocusOut>', on_box_offset_change)

        # При выборе другой грани обновляем поле ввода
        def on_face_change(*args):
            """При выборе другой грани обновляем поле ввода"""
            face_name = selected_face_var.get()
            current_value = face_offsets.get(face_name, 0)
            box_offset_var.set(current_value)
            box_offset_entry.delete(0, tk.END)
            box_offset_entry.insert(0, f"{current_value:.4f}")

        selected_face_var.trace_add('write', on_face_change)

        # --- Кнопка сброса всех граней ---
        reset_box_btn = ttk.Button(box_controls_frame, text="Сбросить все грани")
        reset_box_btn.pack(fill='x', pady=5)

        # --- Информация о гранях ---
        info_frame = ttk.LabelFrame(box_controls_frame, text="Информация о гранях", padding=5)
        info_frame.pack(fill='x', pady=5)

        # Таблица с информацией о гранях
        info_text = tk.Text(info_frame, height=6, width=30, font=('Courier', 8))
        info_text.pack(fill='both', expand=True)

        # Заполняем информацию о гранях
        def update_info_text():
            info_text.config(state='normal')
            info_text.delete(1.0, tk.END)
            info_text.insert(tk.END, "Грани куба:\n")
            info_text.insert(tk.END, "━" * 25 + "\n")
            for face_name, color in face_colors.items():
                offset = face_offsets.get(face_name, 0)
                info_text.insert(tk.END, f"{face_name[:10]}: {offset:.2f}\n", color)
            info_text.config(state='disabled')

        # Настраиваем теги цвета для текста
        for color_name, color_code in face_colors.items():
            short_name = color_name[:10]
            info_text.tag_config(short_name, foreground=color_code)

        update_info_text()

        # Привязываем события для GUI коробки
        face_combo.bind('<<ComboboxSelected>>', lambda e: create_box_planes())
        reset_box_btn.config(command=reset_all_box_offsets)

        # Список виджетов коробки (без чекбокса скрытия, он добавляется отдельно)
        box_control_widgets = [
            face_select_frame,
            hide_box_planes_checkbox,
            offset_frame,
            reset_box_btn,
            info_frame
        ]

        # Изначально скрываем элементы управления коробкой
        for widget in box_control_widgets:
            widget.pack_forget()
        box_controls_frame.pack_forget()

        # Упаковываем frame с элементами коробки (изначально скрыт)
        box_controls_frame.pack(fill='x', pady=5)
        # Но скрываем все виджеты внутри
        for widget in box_control_widgets:
            widget.pack_forget()

        # --- СПИСОК ВИДЖЕТОВ УПРАВЛЕНИЯ ПЛОСКОСТЬЮ (в правильном порядке) ---
        plane_control_widgets = [
            point_label,
            normal_label,
            hide_plane_checkbox,
            color_frame,
            point_subsection_header,  # Заголовок подсекции смещения
            point_offset_frame,  # Содержимое подсекции смещения
            rotation_subsection_header,  # Заголовок подсекции вращения
            rotation_frame,  # Содержимое подсекции вращения
            show_plane_frame,
            reset_button_frame,  # Кнопка сброса
        ]

        # Изначально скрываем все виджеты управления плоскостью
        for widget in plane_control_widgets:
            widget.pack_forget()

        # Функции для сворачивания/разворачивания
        def toggle_plane_section():
            nonlocal plane_section_visible
            if plane_section_visible.get():
                cut_frame.pack_forget()
                toggle_plane_btn.config(text="▶")
                plane_section_visible.set(False)
            else:
                cut_frame.pack(fill='x', pady=(0, 15), after=plane_section_header)
                toggle_plane_btn.config(text="▼")
                plane_section_visible.set(True)

        def toggle_point_subsection():
            nonlocal point_subsection_visible
            if point_subsection_visible.get():
                point_offset_frame.pack_forget()
                toggle_point_btn.config(text="▶")
                point_subsection_visible.set(False)
            else:
                point_offset_frame.pack(fill='x', pady=5, after=point_subsection_header)
                toggle_point_btn.config(text="▼")
                point_subsection_visible.set(True)

        def toggle_rotation_subsection():
            nonlocal rotation_subsection_visible
            if rotation_subsection_visible.get():
                rotation_frame.pack_forget()
                toggle_rotation_btn.config(text="▶")
                rotation_subsection_visible.set(False)
            else:
                rotation_frame.pack(fill='x', pady=5, after=rotation_subsection_header)
                toggle_rotation_btn.config(text="▼")
                rotation_subsection_visible.set(True)
    except Exception as e:
        tk.messagebox.showerror("Ошибка", f"Не удалось построить 3D график:\n{str(e)}")

third_button = tk.Button(buttons_frame, text="Создание 3d графика", command=_3d_button_action)
third_button.pack(fill='x', pady=5)


### Кнопки сохранения и загрузки конфигурации

def save_config():
    """Сохранение конфигурации в TXT файл"""
    # Собираем все настройки из текущего окна
    config_lines = [
        f"GRID_FROM_FILE={grid_from_file_var.get()}",
        f"EQUATION={equation_var.get()}",
        f"X_MIN={x_min_entry.get()}",
        f"X_MAX={x_max_entry.get()}",
        f"Y_MIN={y_min_entry.get()}",
        f"Y_MAX={y_max_entry.get()}",
        f"SHAG_X={shag_X_entry.get()}",
        f"SHAG_Y={shag_Y_entry.get()}",
        f"GRID_DEPTH={glub_value.get()}",
        f"AUTO_ISO={auto_iso_var.get()}",
        f"PROGRESS_TYPE={'geometric' if show_grid_var.get() else 'arithmetic'}",
        f"ISOLINES_COUNT={const_prog_value.get()}"
    ]

    # Сохраняем ручные изолинии
    manual_iso_values = get_manual_isolines_values()
    if manual_iso_values:
        config_lines.append(f"MANUAL_ISOLINES={' '.join(str(v) for v in manual_iso_values)}")

    # Сохраняем настройки сглаживания
    config_lines.extend([
        f"USE_SPLINE={use_spline_var.get()}",
        f"SPLINE_POINTS_COUNT={spline_points_count.get()}"
    ])

    # Сохраняем настройки отображения (только влияющие на визуализацию)
    config_lines.extend([
        f"SHOW_HEATMAP={show_heatmap_var.get()}",
        f"COLORMAP={selected_cmap.get()}",
        f"LEGEND_ALPHA={legend_alpha_var.get()}"
    ])

    # Запрашиваем у пользователя место сохранения
    filename = filedialog.asksaveasfilename(
        defaultextension=".txt",
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        title="Сохранить конфигурацию как"
    )

    if filename:
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write('\n'.join(config_lines))
            tk.messagebox.showinfo("Успех", f"Конфигурация сохранена:\n{filename}")
        except Exception as e:
            tk.messagebox.showerror("Ошибка", f"Не удалось сохранить конфигурацию:\n{e}")


def load_config():
    """Загрузка конфигурации из TXT файла"""
    filename = filedialog.askopenfilename(
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        title="Загрузить конфигурацию"
    )

    if not filename:
        return

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # Создаем словарь с настройками
        config = {}
        for line in lines:
            line = line.strip()
            if '=' in line:
                key, value = line.split('=', 1)
                config[key] = value

        # Применяем настройки
        if 'GRID_FROM_FILE' in config:
            grid_from_file_var.set(config['GRID_FROM_FILE'] == 'True')
            toggle_grid_input_mode()  # Обновляем интерфейс

        if 'EQUATION' in config:
            equation_var.set(config['EQUATION'])

        if 'X_MIN' in config:
            x_min_entry.delete(0, tk.END)
            x_min_entry.insert(0, config['X_MIN'])

        if 'X_MAX' in config:
            x_max_entry.delete(0, tk.END)
            x_max_entry.insert(0, config['X_MAX'])

        if 'Y_MIN' in config:
            y_min_entry.delete(0, tk.END)
            y_min_entry.insert(0, config['Y_MIN'])

        if 'Y_MAX' in config:
            y_max_entry.delete(0, tk.END)
            y_max_entry.insert(0, config['Y_MAX'])

        if 'SHAG_X' in config:
            shag_X_entry.delete(0, tk.END)
            shag_X_entry.insert(0, config['SHAG_X'])

        if 'SHAG_Y' in config:
            shag_Y_entry.delete(0, tk.END)
            shag_Y_entry.insert(0, config['SHAG_Y'])

        if 'GRID_DEPTH' in config:
            try:
                glub_value.set(int(config['GRID_DEPTH']))
            except:
                pass

        # Настройки изолиний
        if 'AUTO_ISO' in config:
            auto_iso_var.set(config['AUTO_ISO'] == 'True')
            toggle_iso_mode()  # Обновляем интерфейс

        if 'PROGRESS_TYPE' in config:
            show_grid_var.set(config['PROGRESS_TYPE'] == 'geometric')
            update_checkbox_text()

        if 'ISOLINES_COUNT' in config:
            try:
                const_prog_value.set(int(config['ISOLINES_COUNT']))
            except:
                pass

        if 'MANUAL_ISOLINES' in config:
            # Очищаем существующие
            clear_manual_isolines()

            # Добавляем загруженные значения
            values_str = config['MANUAL_ISOLINES'].split()
            for value_str in values_str:
                try:
                    value = float(value_str)
                    formatted = format_iso_value(str(value))
                    if formatted:
                        formatted_str, float_value = formatted
                        add_manual_iso_line(formatted_str)
                        # Блокировка добавленных строк
                        if manual_isolines:
                            last_frame, last_entry, last_btn, last_mode = manual_isolines[-1]
                            last_entry.config(state='readonly')
                            if not last_mode.get():
                                last_btn.config(text="− Удалить")
                                last_mode.set(True)
                except:
                    pass

            # Удаляем первую пустую строку, если есть изолинии
            if manual_isolines:
                # Первая строка всегда пустая (создана в clear_manual_isolines)
                first_frame, first_entry, first_btn, first_mode = manual_isolines[0]
                if first_entry.get().strip() == "":  # Проверяем, что она действительно пустая
                    first_frame.destroy()
                    manual_isolines.pop(0)

            # Добавляем одну пустую строку в конце
            add_manual_iso_line()
            if manual_isolines:
                last_frame, last_entry, last_btn, last_mode = manual_isolines[-1]
                if last_entry.get().strip() == "":
                    last_btn.config(text="+ Добавить")
                    last_mode.set(False)

        # Настройки сглаживания
        if 'USE_SPLINE' in config:
            use_spline_var.set(config['USE_SPLINE'] == 'True')
            toggle_spline_input()  # Обновляем интерфейс

        if 'SPLINE_POINTS_COUNT' in config:
            try:
                spline_points_count.set(int(config['SPLINE_POINTS_COUNT']))
            except:
                pass

        # Настройки отображения (только влияющие на визуализацию)
        if 'SHOW_HEATMAP' in config:
            show_heatmap_var.set(config['SHOW_HEATMAP'] == 'True')

        if 'COLORMAP' in config:
            if config['COLORMAP'] in available_colormaps:
                selected_cmap.set(config['COLORMAP'])

        if 'LEGEND_ALPHA' in config:
            legend_alpha_var.set(config['LEGEND_ALPHA'] == 'True')
            toggle_legend_alpha()

        tk.messagebox.showinfo("Успех", f"Конфигурация загружена:\n{filename}")

        # Автоматически обновляем отображение после загрузки конфигурации
        create_isoline()

    except Exception as e:
        tk.messagebox.showerror("Ошибка", f"Не удалось загрузить конфигурацию:\n{e}")


# Функция для активации/деактивации кнопок конфигурации
def update_config_buttons_state():
    """Активирует кнопки сохранения/загрузки конфигурации при первом запуске"""
    save_config_btn.config(state='normal')
    load_config_btn.config(state='normal')


# Фрейм для кнопок
config_button_frame = tk.Frame(widget_frame)
config_button_frame.pack(anchor='w', padx=10, pady=(20, 10), fill='x')

# Кнопка сохранения
save_config_btn = ttk.Button(
    config_button_frame,
    text="💾 Сохранить конфиг",
    command=save_config,
    state='disabled'
)
save_config_btn.pack(side='left', padx=(0, 10))

# Кнопка загрузки
load_config_btn = ttk.Button(
    config_button_frame,
    text="📂 Загрузить конфиг",
    command=load_config,
    state='disabled'
)
load_config_btn.pack(side='left')

# Активируем кнопки после загрузки всех компонентов
window.after(100, update_config_buttons_state)

window.mainloop()