import { useState } from "react";
import {
  DndContext,
  closestCenter,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { BarChart3, GripVertical, Kanban, Layers } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface TaskItem {
  id: string;
  title: string;
  unit: string;
  status: "Antrean" | "Diproses" | "Selesai";
}

const INITIAL_TASKS: TaskItem[] = [
  { id: "t-1", title: "Telaah Naskah SE Nataru 2026", unit: "PUU", status: "Diproses" },
  { id: "t-2", title: "Verifikasi Nota Dinas Tier 1", unit: "SETDITJEN", status: "Antrean" },
  { id: "t-3", title: "Rekap SLA Surat Masuk ULA", unit: "ULA", status: "Selesai" },
];

const SLA_DATA = [
  { unit: "SETDITJEN", tepatWaktu: 18, lewatBatas: 2 },
  { unit: "SUPD I", tepatWaktu: 14, lewatBatas: 1 },
  { unit: "SUPD II", tepatWaktu: 21, lewatBatas: 3 },
  { unit: "SUPD III", tepatWaktu: 12, lewatBatas: 1 },
  { unit: "SUPD IV", tepatWaktu: 16, lewatBatas: 0 },
];

function SortableCard({ item }: { item: TaskItem }) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({
    id: item.id,
  });
  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-3 shadow-xs dark:border-slate-700 dark:bg-slate-800"
    >
      <div className="flex items-center gap-3">
        <button
          type="button"
          {...attributes}
          {...listeners}
          className="cursor-grab text-slate-400 hover:text-slate-600"
          aria-label={`Geser ${item.title}`}
        >
          <GripVertical className="h-4 w-4" />
        </button>
        <div>
          <p className="text-sm font-medium">{item.title}</p>
          <p className="text-xs text-slate-500 dark:text-slate-400">Unit: {item.unit}</p>
        </div>
      </div>
      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-700 dark:text-slate-200">
        {item.status}
      </span>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<"kanban" | "chart">("kanban");
  const [tasks, setTasks] = useState<TaskItem[]>(INITIAL_TASKS);
  const sensors = useSensors(useSensor(PointerSensor));

  function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    setTasks((prev) => {
      const oldIndex = prev.findIndex((i) => i.id === active.id);
      const newIndex = prev.findIndex((i) => i.id === over.id);
      return arrayMove(prev, oldIndex, newIndex);
    });
  }

  return (
    <div className="min-h-screen p-4 sm:p-6">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4 dark:border-slate-700">
        <div className="flex items-center gap-2.5">
          <Layers className="h-5 w-5 text-blue-600" />
          <div>
            <h1 className="text-base font-semibold">Satria Live App Canvas</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Sandbox Terisolasi (:8113) — Lapisan 3
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setTab("kanban")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "kanban"
                ? "bg-blue-600 text-white"
                : "bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200"
            }`}
          >
            <Kanban className="h-3.5 w-3.5" />
            Urutan Disposisi
          </button>
          <button
            type="button"
            onClick={() => setTab("chart")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "chart"
                ? "bg-blue-600 text-white"
                : "bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200"
            }`}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            Analitik SLA
          </button>
        </div>
      </header>

      {tab === "kanban" ? (
        <DndContext
          sensors={sensors}
          collisionDetection={closestCenter}
          onDragEnd={handleDragEnd}
        >
          <SortableContext
            items={tasks.map((t) => t.id)}
            strategy={verticalListSortingStrategy}
          >
            <div className="space-y-2.5">
              {tasks.map((item) => (
                <SortableCard key={item.id} item={item} />
              ))}
            </div>
          </SortableContext>
        </DndContext>
      ) : (
        <div className="h-72 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={SLA_DATA}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="unit" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="tepatWaktu" name="Tepat Waktu" fill="#2563eb" />
              <Bar dataKey="lewatBatas" name="Lewat SLA" fill="#f59e0b" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
