import tkinter as tk

CELL_W = 120
CELL_H = 70
PORT_R = 6
WIRE_COLOR = "#ff7cd6"


# =====================================================
#                       WIRE
# =====================================================

class Wire:
    def __init__(self, app, src, src_i, dst, dst_i):
        self.app = app
        self.src = src
        self.src_i = src_i
        self.dst = dst
        self.dst_i = dst_i
        self.item = None
        self.draw()

    def draw(self):
        c = self.app.canvas
        if self.item:
            c.delete(self.item)

        x1, y1 = self.src.port_pos("out", self.src_i)
        x2, y2 = self.dst.port_pos("in", self.dst_i)
        mx = (x1 + x2) / 2

        self.item = c.create_line(
            x1, y1,
            mx, y1,
            mx, y2,
            x2, y2,
            width=3,
            smooth=True,
            fill=WIRE_COLOR
        )
        c.tag_lower(self.item)


# =====================================================
#                       CELL
# =====================================================

class Cell:
    cid = 1

    def __init__(self, app, x, y, kind):
        self.app = app
        self.kind = kind
        self.id = Cell.cid
        Cell.cid += 1

        self.x = x
        self.y = y
        self.tag = f"cell_{self.id}"

        self.value = 0 if kind == "IN" else None
        self.inputs = {}
        self.outputs = []

        self.draw()

    def draw(self):
        c = self.app.canvas
        x1, y1 = self.x, self.y
        x2, y2 = x1 + CELL_W, y1 + CELL_H

        self.rect = c.create_rectangle(
            x1, y1, x2, y2,
            fill="#f0f0f0",
            outline="black",
            width=2,
            tags=(self.tag,)
        )

        self.label = c.create_text(
            x1 + 10, y1 + 8,
            anchor="nw",
            text=f"{self.kind} #{self.id}",
            font=("Arial", 10, "bold"),
            tags=(self.tag,)
        )

        if self.kind == "IN":
            self.btn = tk.Button(self.app.root, text="IN:0", command=self.toggle)
            self.btn_win = c.create_window(
                x1 + 10, y1 + 35,
                anchor="nw",
                window=self.btn,
                tags=(self.tag,)
            )

        self.in_ports = []
        self.out_ports = []

        in_count = 0 if self.kind == "IN" else (1 if self.kind in ("NOT", "OUT") else 2)
        out_count = 0 if self.kind == "OUT" else 1

        for i in range(in_count):
            self.in_ports.append(self.make_port("in", i, in_count))

        for i in range(out_count):
            self.out_ports.append(self.make_port("out", i, out_count))

        for it in (self.rect, self.label):
            c.tag_bind(it, "<ButtonPress-3>", self.start_move)
            c.tag_bind(it, "<B3-Motion>", self.move)

    def make_port(self, ptype, idx, count):
        c = self.app.canvas
        px = self.x - PORT_R if ptype == "in" else self.x + CELL_W + PORT_R
        py = self.y + CELL_H * (idx + 1) / (count + 1)

        p = c.create_oval(
            px - PORT_R, py - PORT_R,
            px + PORT_R, py + PORT_R,
            fill="white",
            outline="black",
            tags=(self.tag,)
        )

        c.tag_raise(p)
        c.tag_bind(p, "<Button-1>",
                   lambda e: self.app.port_click(self, ptype, idx))
        return p

    def port_pos(self, ptype, idx):
        ports = self.in_ports if ptype == "in" else self.out_ports
        x1, y1, x2, y2 = self.app.canvas.coords(ports[idx])
        return (x1 + x2) / 2, (y1 + y2) / 2

    def toggle(self):
        self.value ^= 1
        self.btn.config(text=f"IN:{self.value}")
        self.app.evaluate()

    def eval(self, cache):
        if self.id in cache:
            return cache[self.id]

        if self.kind == "IN":
            cache[self.id] = self.value
            return self.value

        vals = []
        for i in range(len(self.in_ports)):
            w = self.inputs.get(i)
            vals.append(w.src.eval(cache) if w else 0)

        if self.kind == "AND":
            r = all(vals)
        elif self.kind == "OR":
            r = any(vals)
        elif self.kind == "NOT":
            r = not vals[0]
        elif self.kind == "NAND":
            r = not all(vals)
        elif self.kind == "NOR":
            r = not any(vals)
        elif self.kind == "OUT":
            r = vals[0]
        else:
            r = 0

        cache[self.id] = int(r)
        return cache[self.id]

    def start_move(self, e):
        self.app.drag = self
        self.app.last = (e.x, e.y)

    def move(self, e):
        dx = e.x - self.app.last[0]
        dy = e.y - self.app.last[1]
        self.app.last = (e.x, e.y)

        self.x += dx
        self.y += dy
        self.app.canvas.move(self.tag, dx, dy)

        for w in self.outputs + list(self.inputs.values()):
            w.draw()


# =====================================================
#                       APP
# =====================================================

class App:
    def __init__(self, root):
        self.root = root
        root.title("Logic Simulator")

        self.canvas = tk.Canvas(root, bg="white")
        self.canvas.pack(fill="both", expand=True)

        self.cells = []
        self.wires = []

        self.connect_from = None
        self.temp_line = None
        self.active_port = None

        self.drag = None
        self.last = (0, 0)

        bar = tk.Frame(root)
        bar.pack()

        for k in ["IN", "OUT", "AND", "OR", "NOT", "NAND", "NOR"]:
            tk.Button(bar, text=k,
                      command=lambda t=k: self.add_cell(t)).pack(side="left")

        tk.Button(bar, text="DEL", fg="red",
                  command=self.clear_all).pack(side="left")

        self.canvas.bind("<Motion>", self.mouse_move)
        root.bind("<Escape>", lambda e: self.cancel())

    def add_cell(self, kind):
        self.cells.append(Cell(self, 60, 60 + len(self.cells) * 80, kind))

    def clear_all(self):
        self.cancel()
        self.canvas.delete("all")
        self.cells.clear()
        self.wires.clear()
        Cell.cid = 1

    def port_click(self, cell, ptype, idx):
        c = self.canvas

        if not self.connect_from and ptype == "out":
            self.connect_from = (cell, idx)
            self.active_port = cell.out_ports[idx]
            c.itemconfig(self.active_port, fill=WIRE_COLOR)

            x, y = cell.port_pos("out", idx)
            self.temp_line = c.create_line(
                x, y, x, y,
                width=3,
                smooth=True,
                fill=WIRE_COLOR
            )
            c.tag_lower(self.temp_line)
            return

        if self.connect_from and ptype == "in":
            src, sidx = self.connect_from
            if idx in cell.inputs:
                return

            w = Wire(self, src, sidx, cell, idx)
            self.wires.append(w)
            src.outputs.append(w)
            cell.inputs[idx] = w

            self.cancel()
            self.evaluate()

    def mouse_move(self, e):
        if not self.temp_line:
            return

        src, idx = self.connect_from
        x1, y1 = src.port_pos("out", idx)
        mx = (x1 + e.x) / 2

        self.canvas.coords(
            self.temp_line,
            x1, y1,
            mx, y1,
            mx, e.y,
            e.x, e.y
        )

    def cancel(self):
        if self.temp_line:
            self.canvas.delete(self.temp_line)
        if self.active_port:
            self.canvas.itemconfig(self.active_port, fill="white")

        self.temp_line = None
        self.active_port = None
        self.connect_from = None

    def evaluate(self):
        cache = {}
        for c in self.cells:
            v = c.eval(cache)
            self.canvas.itemconfig(
                c.rect,
                fill="#c8ffc8" if v else "#ffc8c8"
            )


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
