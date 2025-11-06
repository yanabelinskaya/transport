import tkinter as tk
from tkinter import ttk, messagebox

TOLERANCE = 1e-6
DEFAULT_TEXT_COLOR = "#202020"
ALLOCATION_COLOR = "#ffb347"
ALLOCATION_DONE_COLOR = "#ffd27f"
BLOCKED_COLOR = "#d4d4d4"
BLOCKED_TEXT_COLOR = "#555555"
HEADER_BG = "#efefef"


def balance_problem(costs, supply, demand):
    cost_matrix = [row[:] for row in costs]
    supply_list = supply[:]
    demand_list = demand[:]
    row_labels = [f"Пост {i + 1}" for i in range(len(costs))]
    if costs:
        col_labels = [f"Потр {j + 1}" for j in range(len(costs[0]))]
    else:
        col_labels = [f"Потр {j + 1}" for j in range(len(demand))]
    messages = []

    total_supply = sum(supply_list)
    total_demand = sum(demand_list)

    if abs(total_supply - total_demand) <= TOLERANCE:
        return cost_matrix, supply_list, demand_list, row_labels, col_labels, messages

    if total_supply > total_demand:
        diff = total_supply - total_demand
        demand_list.append(diff)
        col_labels.append("Фиктивный потребитель")
        for row in cost_matrix:
            row.append(0.0)
        messages.append(
            f"Добавлен фиктивный потребитель с потребностью {diff:.2f} (стоимость 0)."
        )
    else:
        diff = total_demand - total_supply
        supply_list.append(diff)
        row_labels.append("Фиктивный поставщик")
        col_count = len(demand_list)
        cost_matrix.append([0.0] * col_count)
        messages.append(
            f"Добавлен фиктивный поставщик с запасом {diff:.2f} (стоимость 0)."
        )

    return cost_matrix, supply_list, demand_list, row_labels, col_labels, messages


def northwest_corner(costs, supply, demand):
    m = len(supply)
    n = len(demand)
    allocation = [[0.0 for _ in range(n)] for _ in range(m)]
    steps = []

    supply_left = supply[:]
    demand_left = demand[:]
    i = 0
    j = 0

    def is_zero(value):
        return abs(value) <= TOLERANCE

    while i < m and j < n:
        if is_zero(supply_left[i]):
            i += 1
            continue
        if is_zero(demand_left[j]):
            j += 1
            continue

        amount = min(supply_left[i], demand_left[j])
        allocation[i][j] = amount
        supply_left[i] -= amount
        demand_left[j] -= amount
        if is_zero(supply_left[i]):
            supply_left[i] = 0.0
        if is_zero(demand_left[j]):
            demand_left[j] = 0.0
        steps.append(
            {
                "row": i,
                "col": j,
                "amount": amount,
                "supply_left": supply_left[i],
                "demand_left": demand_left[j],
            }
        )

        if is_zero(supply_left[i]) and is_zero(demand_left[j]):
            i += 1
            j += 1
        elif is_zero(supply_left[i]):
            i += 1
        elif is_zero(demand_left[j]):
            j += 1

    total_cost = 0.0
    for r in range(m):
        for c in range(n):
            total_cost += allocation[r][c] * costs[r][c]

    return allocation, steps, total_cost


class TransportApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Метод северо-западного угла")
        self.geometry("940x640")
        self.minsize(860, 600)

        self.suppliers_var = tk.IntVar(value=3)
        self.consumers_var = tk.IntVar(value=3)
        self.animation_speed_var = tk.IntVar(value=900)
        self.animation_speed = 900
        self.animation_speed_var.trace_add("write", self._on_animation_speed_change)

        self.cost_entries = []
        self.supply_entries = []
        self.demand_entries = []
        self.result_cells = []
        self.cost_matrix_for_display = []
        self.row_labels = []
        self.col_labels = []
        self.animation_job = None
        self.animation_steps = []
        self.animation_index = 0
        self.previous_cell_coords = None
        self.allocated_cells = set()
        self.blocked_cells = set()

        self._build_layout()
        self._on_animation_speed_change()
        self.build_matrix_inputs()

    def _build_layout(self):
        control_frame = ttk.LabelFrame(self, text="Параметры задачи")
        control_frame.pack(fill="x", padx=12, pady=8)

        ttk.Label(control_frame, text="Поставщики:").grid(row=0, column=0, padx=6, pady=6)
        suppliers_spin = tk.Spinbox(
            control_frame, from_=1, to=8, width=5, textvariable=self.suppliers_var
        )
        suppliers_spin.grid(row=0, column=1, padx=6, pady=6)

        ttk.Label(control_frame, text="Потребители:").grid(row=0, column=2, padx=6, pady=6)
        consumers_spin = tk.Spinbox(
            control_frame, from_=1, to=8, width=5, textvariable=self.consumers_var
        )
        consumers_spin.grid(row=0, column=3, padx=6, pady=6)

        ttk.Label(control_frame, text="Анимация (мс):").grid(row=0, column=4, padx=6, pady=6)
        speed_spin = tk.Spinbox(
            control_frame,
            from_=100,
            to=5000,
            increment=100,
            width=6,
            textvariable=self.animation_speed_var,
            command=self._on_animation_speed_change,
        )
        speed_spin.grid(row=0, column=5, padx=6, pady=6)

        ttk.Button(
            control_frame, text="Создать таблицу", command=self.build_matrix_inputs
        ).grid(row=0, column=6, padx=10, pady=6)
        ttk.Button(control_frame, text="Решить", command=self.solve_problem).grid(
            row=0, column=7, padx=10, pady=6
        )

        control_frame.columnconfigure(8, weight=1)

        self.input_frame = ttk.LabelFrame(self, text="Исходные данные")
        self.input_frame.pack(fill="x", padx=12, pady=8)

        self.matrix_frame = ttk.Frame(self.input_frame)
        self.matrix_frame.pack(fill="x", padx=6, pady=6)

        self.result_frame = ttk.LabelFrame(self, text="Результат")
        self.result_frame.pack(fill="both", expand=True, padx=12, pady=8)

        self.status_var = tk.StringVar(
            value="Заполните таблицу стоимостей, запасы и потребности, затем нажмите «Решить»."
        )
        ttk.Label(self.result_frame, textvariable=self.status_var).pack(
            anchor="w", padx=10, pady=6
        )

        self.result_grid_frame = ttk.Frame(self.result_frame)
        self.result_grid_frame.pack(fill="both", expand=True, padx=6, pady=6)

        log_frame = ttk.LabelFrame(self.result_frame, text="Ход решения")
        log_frame.pack(fill="both", expand=True, padx=8, pady=8)

        self.log_text = tk.Text(log_frame, height=10, wrap="word", state="disabled")
        self.log_text.pack(fill="both", expand=True, padx=4, pady=4)

        self.total_cost_var = tk.StringVar(value="")
        ttk.Label(self.result_frame, textvariable=self.total_cost_var).pack(
            anchor="w", padx=10, pady=4
        )

    def build_matrix_inputs(self):
        self._stop_animation()
        m = max(1, int(self.suppliers_var.get()))
        n = max(1, int(self.consumers_var.get()))

        for widget in self.matrix_frame.winfo_children():
            widget.destroy()

        self.cost_entries = []
        self.supply_entries = []
        self.demand_entries = []

        ttk.Label(self.matrix_frame, text="").grid(row=0, column=0, padx=4, pady=4)
        for j in range(n):
            ttk.Label(self.matrix_frame, text=f"Потр {j + 1}").grid(
                row=0, column=j + 1, padx=4, pady=4
            )
        ttk.Label(self.matrix_frame, text="Запасы").grid(row=0, column=n + 1, padx=4, pady=4)

        for i in range(m):
            ttk.Label(self.matrix_frame, text=f"Пост {i + 1}").grid(
                row=i + 1, column=0, padx=4, pady=4
            )
            row_entries = []
            for j in range(n):
                entry = ttk.Entry(self.matrix_frame, width=8, justify="center")
                entry.grid(row=i + 1, column=j + 1, padx=2, pady=2)
                row_entries.append(entry)
            self.cost_entries.append(row_entries)

            supply_entry = ttk.Entry(self.matrix_frame, width=8, justify="center")
            supply_entry.grid(row=i + 1, column=n + 1, padx=2, pady=2)
            self.supply_entries.append(supply_entry)

        ttk.Label(self.matrix_frame, text="Потребности").grid(
            row=m + 1, column=0, padx=4, pady=4
        )
        for j in range(n):
            entry = ttk.Entry(self.matrix_frame, width=8, justify="center")
            entry.grid(row=m + 1, column=j + 1, padx=2, pady=2)
            self.demand_entries.append(entry)

        self.status_var.set(
            "Заполните таблицу стоимостей, запасы и потребности, затем нажмите «Решить»."
        )
        self.total_cost_var.set("")
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state="disabled")
        for widget in self.result_grid_frame.winfo_children():
            widget.destroy()
        self.result_cells = []

    def solve_problem(self):
        self._stop_animation()
        try:
            costs, supply, demand = self._read_inputs()
        except ValueError as exc:
            messagebox.showerror("Ошибка ввода", str(exc))
            return

        (
            balanced_costs,
            balanced_supply,
            balanced_demand,
            row_labels,
            col_labels,
            balance_messages,
        ) = balance_problem(costs, supply, demand)

        allocation, steps, total_cost = northwest_corner(
            balanced_costs, balanced_supply, balanced_demand
        )

        self.row_labels = row_labels
        self.col_labels = col_labels
        self.cost_matrix_for_display = balanced_costs

        self._show_solution_table(
            allocation, balanced_supply, balanced_demand, balance_messages, steps, total_cost
        )

    def _read_inputs(self):
        if not self.cost_entries or not self.supply_entries or not self.demand_entries:
            raise ValueError("Создайте таблицу исходных данных.")

        costs = []
        for row in self.cost_entries:
            cost_row = []
            for entry in row:
                value = entry.get().strip().replace(",", ".")
                if not value:
                    raise ValueError("Все стоимости должны быть заполнены.")
                try:
                    number = float(value)
                except ValueError as exc:
                    raise ValueError("Стоимость должна быть числом.") from exc
                if number < 0:
                    raise ValueError("Стоимость не может быть отрицательной.")
                cost_row.append(number)
            costs.append(cost_row)

        supply = []
        for entry in self.supply_entries:
            value = entry.get().strip().replace(",", ".")
            if not value:
                raise ValueError("Запасы поставщиков должны быть заполнены.")
            try:
                number = float(value)
            except ValueError as exc:
                raise ValueError("Запас должен быть числом.") from exc
            if number < 0:
                raise ValueError("Запас не может быть отрицательным.")
            supply.append(number)

        demand = []
        for entry in self.demand_entries:
            value = entry.get().strip().replace(",", ".")
            if not value:
                raise ValueError("Потребности должны быть заполнены.")
            try:
                number = float(value)
            except ValueError as exc:
                raise ValueError("Потребность должна быть числом.") from exc
            if number < 0:
                raise ValueError("Потребность не может быть отрицательной.")
            demand.append(number)

        if abs(sum(supply)) <= TOLERANCE:
            raise ValueError("Суммарный запас должен быть больше нуля.")
        if abs(sum(demand)) <= TOLERANCE:
            raise ValueError("Суммарная потребность должна быть больше нуля.")

        return costs, supply, demand

    def _show_solution_table(
        self, allocation, supply, demand, balance_messages, steps, total_cost
    ):
        for widget in self.result_grid_frame.winfo_children():
            widget.destroy()

        m = len(supply)
        n = len(demand)
        self.result_cells = [[None for _ in range(n)] for _ in range(m)]

        cell_width = 14

        tk.Label(
            self.result_grid_frame, text="", bg=HEADER_BG, fg=DEFAULT_TEXT_COLOR, width=12, relief="groove"
        ).grid(
            row=0, column=0, sticky="nsew", padx=1, pady=1
        )

        for j, col_name in enumerate(self.col_labels, start=1):
            tk.Label(
                self.result_grid_frame,
                text=col_name,
                bg=HEADER_BG,
                fg=DEFAULT_TEXT_COLOR,
                width=cell_width,
                relief="groove",
            ).grid(row=0, column=j, sticky="nsew", padx=1, pady=1)

        tk.Label(
            self.result_grid_frame,
            text="Запасы",
            bg=HEADER_BG,
            fg=DEFAULT_TEXT_COLOR,
            width=12,
            relief="groove",
        ).grid(row=0, column=n + 1, sticky="nsew", padx=1, pady=1)

        for i, row_name in enumerate(self.row_labels, start=1):
            tk.Label(
                self.result_grid_frame,
                text=row_name,
                bg=HEADER_BG,
                fg=DEFAULT_TEXT_COLOR,
                width=12,
                relief="groove",
            ).grid(row=i, column=0, sticky="nsew", padx=1, pady=1)

            for j in range(n):
                cell_text = f"c={self.cost_matrix_for_display[i - 1][j]:.2f}"
                label = tk.Label(
                    self.result_grid_frame,
                    text=cell_text,
                    width=cell_width,
                    relief="groove",
                    bg="white",
                    fg=DEFAULT_TEXT_COLOR,
                    justify="center",
                )
                label.grid(row=i, column=j + 1, sticky="nsew", padx=1, pady=1)
                self.result_cells[i - 1][j] = label

            tk.Label(
                self.result_grid_frame,
                text=f"{supply[i - 1]:.2f}",
                bg=HEADER_BG,
                fg=DEFAULT_TEXT_COLOR,
                width=12,
                relief="groove",
            ).grid(row=i, column=n + 1, sticky="nsew", padx=1, pady=1)

        tk.Label(
            self.result_grid_frame,
            text="Потребности",
            bg=HEADER_BG,
            fg=DEFAULT_TEXT_COLOR,
            width=12,
            relief="groove",
        ).grid(row=m + 1, column=0, sticky="nsew", padx=1, pady=1)

        for j in range(n):
            tk.Label(
                self.result_grid_frame,
                text=f"{demand[j]:.2f}",
                bg=HEADER_BG,
                fg=DEFAULT_TEXT_COLOR,
                width=cell_width,
                relief="groove",
            ).grid(row=m + 1, column=j + 1, sticky="nsew", padx=1, pady=1)

        for col_index in range(n + 2):
            self.result_grid_frame.columnconfigure(col_index, weight=1)

        self._update_log(balance_messages, steps)
        self.total_cost_var.set(f"Суммарные затраты по опорному плану: {total_cost:.2f}")

        if steps:
            self.status_var.set("Запуск анимации построения опорного плана...")
            self._start_animation(steps)
        else:
            self.status_var.set("Опорный план тривиален (нет распределений).")

    def _update_log(self, balance_messages, steps):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)

        for msg in balance_messages:
            self.log_text.insert(tk.END, f"{msg}\n")
        if balance_messages:
            self.log_text.insert(tk.END, "-" * 40 + "\n")

        if not steps:
            self.log_text.insert(
                tk.END, "Суммарные запасы или потребности равны нулю — распределение не требуется.\n"
            )
        else:
            for idx, step in enumerate(steps, start=1):
                row_name = self.row_labels[step["row"]]
                col_name = self.col_labels[step["col"]]
                self.log_text.insert(
                    tk.END,
                    f"{idx}. x[{row_name}, {col_name}] = {step['amount']:.2f} "
                    f"(осталось запаса: {step['supply_left']:.2f}, потребности: {step['demand_left']:.2f})\n",
                )

        self.log_text.configure(state="disabled")

    def _stop_animation(self):
        if self.animation_job is not None:
            self.after_cancel(self.animation_job)
            self.animation_job = None
        if self.previous_cell_coords is not None and self.result_cells:
            row, col = self.previous_cell_coords
            if 0 <= row < len(self.result_cells) and 0 <= col < len(self.result_cells[row]):
                cell = self.result_cells[row][col]
                if cell is not None:
                    cell.configure(bg=ALLOCATION_DONE_COLOR, fg=DEFAULT_TEXT_COLOR)
        self.animation_steps = []
        self.animation_index = 0
        self.previous_cell_coords = None
        self.allocated_cells.clear()
        self.blocked_cells.clear()

    def _on_animation_speed_change(self, *args):
        try:
            value = int(self.animation_speed_var.get())
        except (tk.TclError, ValueError):
            return
        self.animation_speed = max(50, value)

    def _mark_blocked_row(self, row, start_col):
        if not self.result_cells or row >= len(self.result_cells):
            return
        for col in range(start_col, len(self.result_cells[row])):
            if col >= len(self.result_cells[row]):
                continue
            cell = self.result_cells[row][col]
            if cell is None:
                continue
            if (row, col) in self.allocated_cells:
                continue
            if (row, col) in self.blocked_cells:
                continue
            cost_value = self.cost_matrix_for_display[row][col]
            cell.configure(
                text=f"c={cost_value:.2f}",
                bg=BLOCKED_COLOR,
                fg=BLOCKED_TEXT_COLOR,
            )
            self.blocked_cells.add((row, col))

    def _mark_blocked_column(self, col, start_row):
        if not self.result_cells or not self.result_cells[0]:
            return
        for row in range(start_row, len(self.result_cells)):
            if col >= len(self.result_cells[row]):
                continue
            cell = self.result_cells[row][col]
            if cell is None:
                continue
            if (row, col) in self.allocated_cells:
                continue
            if (row, col) in self.blocked_cells:
                continue
            cost_value = self.cost_matrix_for_display[row][col]
            cell.configure(
                text=f"c={cost_value:.2f}",
                bg=BLOCKED_COLOR,
                fg=BLOCKED_TEXT_COLOR,
            )
            self.blocked_cells.add((row, col))

    def _start_animation(self, steps):
        self._stop_animation()
        self.animation_steps = steps
        self.animation_index = 0
        self.previous_cell_coords = None
        self.allocated_cells.clear()
        self.blocked_cells.clear()
        self.animation_job = self.after(50, self._animate_next_step)

    def _animate_next_step(self):
        self.animation_job = None
        if self.previous_cell_coords is not None:
            prev_row, prev_col = self.previous_cell_coords
            if (
                0 <= prev_row < len(self.result_cells)
                and 0 <= prev_col < len(self.result_cells[prev_row])
            ):
                prev_cell = self.result_cells[prev_row][prev_col]
                if prev_cell is not None:
                    prev_cell.configure(bg=ALLOCATION_DONE_COLOR, fg=DEFAULT_TEXT_COLOR)

        if self.animation_index >= len(self.animation_steps):
            self.status_var.set("Опорное решение построено.")
            self.previous_cell_coords = None
            return

        step = self.animation_steps[self.animation_index]
        row = step["row"]
        col = step["col"]

        if row >= len(self.result_cells) or col >= len(self.result_cells[row]):
            self.animation_index += 1
            self.animation_job = self.after(self.animation_speed, self._animate_next_step)
            return

        cell = self.result_cells[row][col]
        if cell is None:
            self.animation_index += 1
            self.animation_job = self.after(self.animation_speed, self._animate_next_step)
            return

        cost_value = self.cost_matrix_for_display[row][col]
        cell.configure(
            text=f"c={cost_value:.2f}\nx={step['amount']:.2f}",
            bg=ALLOCATION_COLOR,
            fg=DEFAULT_TEXT_COLOR,
        )

        row_name = self.row_labels[row]
        col_name = self.col_labels[col]
        self.status_var.set(
            f"Шаг {self.animation_index + 1}: распределяем {step['amount']:.2f} "
            f"между {row_name} и {col_name}."
        )

        self.allocated_cells.add((row, col))
        self.previous_cell_coords = (row, col)

        if abs(step["supply_left"]) <= TOLERANCE:
            self._mark_blocked_row(row, col + 1)
        if abs(step["demand_left"]) <= TOLERANCE:
            self._mark_blocked_column(col, row + 1)

        self.animation_index += 1
        self.animation_job = self.after(self.animation_speed, self._animate_next_step)


if __name__ == "__main__":
    app = TransportApp()
    app.mainloop()
