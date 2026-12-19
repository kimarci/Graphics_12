"""Лабораторная № 12. Поверхности Безье и Ду–Сабина."""
from math import cos, sin, radians, isfinite
from functools import lru_cache
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

MODES = ("Поверхность Безье", "Поверхность Ду–Сабина")


def levels(points, t):
    yield points
    while len(points) > 1:
        points = [tuple((1-t)*a+t*b for a,b in zip(p,q)) for p,q in zip(points,points[1:])]
        yield points


def bezier(points, t):
    return list(levels(points, t))[-1][0]


def surface(grid, n):
    return [[bezier([bezier(row, i/n) for row in grid], j/n)
             for i in range(n+1)] for j in range(n+1)]


def subdivide(vertices, faces):
    refined, result = [], []
    corners, edges = {}, {}
    for fid, face in enumerate(faces):
        n = len(face)
        indices = []
        for i, v in enumerate(face):
            weights = [(n+5)/(4*n) if i == j else
                       (3+2*cos(2*3.141592653589793*(i-j)/n))/(4*n) for j in range(n)]
            idx = len(refined)
            refined.append(tuple(sum(w*vertices[k][axis] for w,k in zip(weights,face))
                                 for axis in range(3)))
            corners[fid,v] = idx
            indices.append(idx)
        result.append(indices)
        for a,b in zip(face, face[1:]+face[:1]):
            edges.setdefault(tuple(sorted((a,b))), []).append((fid,a,b))
    rings = {}
    for items in edges.values():
        if len(items) != 2:
            continue
        (f,a,b),(g,_,_) = items
        fa,fb,ga,gb = corners[f,a],corners[f,b],corners[g,a],corners[g,b]
        result.append([fb,fa,ga,gb])
        for v,x,y in ((a,fa,ga),(b,fb,gb)):
            ring = rings.setdefault(v,{})
            ring.setdefault(x,[]).append(y)
            ring.setdefault(y,[]).append(x)
    for ring in rings.values():
        if not all(len(neighbors)==2 for neighbors in ring.values()):
            continue
        first = next(iter(ring))
        face = [first]
        prev, cur = first, ring[first][0]
        while cur != first:
            face.append(cur)
            nxt = next(v for v in ring[cur] if v != prev)
            prev,cur = cur,nxt
        result.append(face[::-1])
    return refined,result


class App:
    def __init__(self, root):
        self.root = root
        root.title("Поверхности — вариант 18")
        root.geometry("1000x640+25+25")
        self.mode = tk.StringVar(value=MODES[0])
        self.divisions = tk.StringVar(value="12")
        self.original = tk.BooleanVar(value=True)
        self.refined = tk.BooleanVar(value=True)
        self.status = tk.StringVar()
        self.angles = [28, -25, -12]
        self.zoom = 1.0
        self.grid = []
        self.base = []
        self.samples, self.steps = 12, 0
        self.drag = None
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        choice = ttk.Combobox(bar, textvariable=self.mode, values=MODES,
                              width=25, state="readonly")
        choice.pack(side="left")
        choice.bind("<<ComboboxSelected>>", self.draw)
        ttk.Label(bar, text="Разбиения").pack(side="left", padx=5)
        ttk.Entry(bar, textvariable=self.divisions, width=5).pack(side="left")
        for label, fn in (("Ввести вершины", self.input_points), ("Пример", self.example),
                          ("Построить", self.build), ("Шаг", self.step),
                          ("Сброс", self.clear)):
            ttk.Button(bar, text=label, command=fn).pack(side="left", padx=3)
        options = ttk.Frame(root, padding=(8,0,8,6))
        options.pack(fill="x")
        for label, var in (("Исходные вершины", self.original),
                           ("Вычисленные вершины", self.refined)):
            ttk.Checkbutton(options, text=label, variable=var,
                            command=self.draw).pack(side="left", padx=3)
        for axis, name in enumerate("XYZ"):
            for delta in (-15, 15):
                ttk.Button(options, text=f"{name}{delta:+}°", width=6,
                           command=lambda a=axis,d=delta:self.turn(a,d)).pack(side="left", padx=2)
        ttk.Label(root,textvariable=self.status,padding=(8,0)).pack(anchor="w")
        self.canvas = tk.Canvas(root, bg="white")
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.canvas.bind("<Configure>", self.draw)
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<Button-1>", self.grab)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", lambda _: setattr(self,"drag",None))
        self.draw()

    def clear(self):
        self.grid, self.base = [], []
        self.steps = 0
        self.angles[:] = [28,-25,-12]
        self.zoom = 1
        self.draw()

    def example(self):
        self.grid = [[(i-1.5,j-1.5,z) for i,z in enumerate(row)]
                     for j,row in enumerate(((0,.3,.1,0),(.1,1.8,-1.2,0),
                                              (0,1.1,1.6,.2),(0,.2,.1,0)))]
        self.base = [(-1.25,-1,0),(1.2,-1,0),(1.3,.65,0),(.45,1.25,0),(-1.2,.8,0)]
        self.steps = 0
        self.draw()

    def input_points(self):
        bezier_mode = self.mode.get() == MODES[0]
        prompt = ("Точки x,y,z через пробел, строки сетки через ;"
                  if bezier_mode else "Вершины выпуклого основания x,y,z через пробел, по контуру.")
        raw = simpledialog.askstring("Контрольные вершины", prompt, parent=self.root)
        if not raw:
            return
        try:
            rows = [[tuple(map(float,p.split(","))) for p in row.split()] for row in raw.split(";")]
            if any(len(p)!=3 or not all(isfinite(x) for x in p) for row in rows for p in row):
                raise ValueError
            if bezier_mode:
                if not 2<=len(rows)<=30 or not 2<=len(rows[0])<=30 or any(len(r)!=len(rows[0]) for r in rows):
                    raise ValueError
                self.grid = rows
            else:
                if len(rows)!=1 or not 3<=len(rows[0])<=40:
                    raise ValueError
                ring=rows[0]
                turns=[(b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])
                       for a,b,c in zip(ring,ring[1:]+ring[:1],ring[2:]+ring[:2])]
                if not (all(x>0 for x in turns) or all(x<0 for x in turns)):
                    raise ValueError
                self.base = ring
                self.steps = 0
            self.draw()
        except ValueError:
            messagebox.showerror("Вершины","Проверьте координаты и форму контрольной сетки.",parent=self.root)

    def number(self):
        n = int(self.divisions.get())
        maximum = 36 if self.mode.get()==MODES[0] else 4
        if not 1<=n<=maximum:
            raise ValueError
        return n

    def build(self):
        try:
            n=self.number()
        except ValueError:
            messagebox.showerror("Разбиения","Укажите 1–36 для Безье или 1–4 для Ду–Сабина.",parent=self.root)
            return
        if self.mode.get()==MODES[0]:
            self.samples=n
        else:
            self.steps=n
        self.draw()

    def step(self):
        if self.mode.get()==MODES[1]:
            self.steps=min(self.steps+1,4)
            self.draw()

    def turn(self, axis, delta):
        self.angles[axis]+=delta
        self.draw()

    def wheel(self, event):
        self.zoom=max(.25,min(4,self.zoom*(1.12 if event.delta>0 else 1/1.12)))
        self.draw()

    def grab(self, event):
        if not self.original.get():
            return
        nearby=[(abs(event.x-x)+abs(event.y-y),row,index)
                for x,y,row,index in self.handles if abs(event.x-x)+abs(event.y-y)<14]
        if nearby:
            _,row,index=min(nearby)
            self.drag=(row,index,event.y)

    def move(self, event):
        if self.drag is None:
            return
        row,index,y=self.drag
        x0,y0,z0=row[index]
        row[index]=(x0,y0,z0+(y-event.y)/max(1,self.factor))
        self.drag=(row,index,event.y)
        self.draw()

    def mesh(self):
        base=self.base
        n=len(base)
        return (base+[(x,y,z+1.6) for x,y,z in base],
                [list(range(n-1,-1,-1)),list(range(n,2*n))]+
                [[i,(i+1)%n,(i+1)%n+n,i+n] for i in range(n)])

    def draw(self,event=None):
        c=self.canvas
        c.delete("all")
        self.handles=[]
        bezier_mode=self.mode.get()==MODES[0]
        rows=self.grid if bezier_mode else [self.base]
        control=[p for row in rows for p in row]
        self.status.set(f"{self.mode.get()} · разбиения: {self.samples if bezier_mode else self.steps}")
        if not control:
            return
        width,height=c.winfo_width(),c.winfo_height()
        center=[(min(p[i] for p in control)+max(p[i] for p in control))/2 for i in range(3)]
        if not bezier_mode:
            center[2]+=.8
        self.factor=self.zoom*min(width,height)/(2.9*max(1,max(
            sum((p[i]-center[i])**2 for i in range(3))**.5 for p in control)))
        a,b,d=map(radians,self.angles)

        def project(p):
            x,y,z=(v-k for v,k in zip(p,center))
            y,z=y*cos(a)-z*sin(a),y*sin(a)+z*cos(a)
            x,z=x*cos(b)+z*sin(b),-x*sin(b)+z*cos(b)
            return width/2+self.factor*(x*cos(d)-y*sin(d)),height/2+self.factor*(x*sin(d)+y*cos(d))

        def wire(vertices, paths, color, dots=False):
            points=list(map(project,vertices))
            for path in paths:
                if len(path)>1:
                    c.create_line(*(v for i in path for v in points[i]),fill=color)
            if dots:
                for x,y in points:
                    c.create_oval(x-2,y-2,x+2,y+2,fill=color,outline="")

        def draw_grid(grid,color,dots):
            h,w=len(grid),len(grid[0])
            paths=[list(range(i*w,(i+1)*w)) for i in range(h)]
            paths.extend(list(range(j,h*w,w)) for j in range(w))
            wire([p for row in grid for p in row],paths,color,dots)

        def draw_mesh(mesh,color,dots):
            v,f=mesh
            wire(v,[path+path[:1] for path in f],color,dots)

        if bezier_mode:
            if self.original.get():
                draw_grid(self.grid,"#8994a2",True)
            key=tuple(tuple(row) for row in self.grid)
            draw_grid(cached_surface(key,self.samples),"#1264bd",self.refined.get())
        else:
            if self.original.get():
                draw_mesh(self.mesh(),"#8994a2",True)
            if self.steps:
                draw_mesh(refine_mesh(self.mesh(),self.steps),
                          "#1264bd",self.refined.get())
        self.handles=[(*project(point),row,i) for row in rows for i,point in enumerate(row)]


@lru_cache(maxsize=8)
def cached_surface(grid, samples):
    return surface(grid,samples)


def refine_mesh(mesh, steps):
    for _ in range(steps):
        mesh=subdivide(*mesh)
    return mesh


if __name__=="__main__":
    root=tk.Tk()
    App(root)
    root.mainloop()