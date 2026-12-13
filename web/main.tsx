import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  LayoutDashboard,
  MessageSquare,
  Server,
  Boxes,
  Network,
  HardDrive,
  Bell,
  Zap,
  CalendarDays,
  ListChecks,
  Brain,
  Plug,
  House,
  Settings,
  Mic,
  ChartNoAxesCombined,
  ScrollText,
  Shield,
  Sun,
  Moon,
  LogOut,
  Menu,
  ChevronRight,
  ArrowUp,
  Paperclip,
  Volume2,
  Cpu,
  MemoryStick,
  Plus,
  Trash2,
  X,
  Check,
  Radio,
  Save,
  Pencil,
  Clock,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import Recorder from "./Recorder";
import Orb from "./Orb";
import { demo, series } from "./demo";
import "./style.css";
const sections = [
  [
    "GENERAL",
    ["Inicio", LayoutDashboard],
    ["Chat", MessageSquare],
    ["Alertas", Bell],
  ],
  [
    "INFRAESTRUCTURA",
    ["Servidores", Server],
    ["Estadísticas", Activity],
    ["Docker", Boxes],
    ["Servicios", Settings],
    ["Red", Network],
    ["Almacenamiento", HardDrive],
  ],
  [
    "ASISTENTE",
    ["Automatizaciones", Zap],
    ["Calendario", CalendarDays],
    ["Tareas", ListChecks],
    ["Memoria", Brain],
    ["Integraciones", Plug],
    ["Dispositivos", House],
  ],
  [
    "SISTEMA",
    ["Inteligencia artificial", Cpu],
    ["Voz", Mic],
    ["Consumo", ChartNoAxesCombined],
    ["Registros", ScrollText],
    ["Seguridad", Shield],
  ],
] as any;
const now = () => Math.floor(Date.now() / 1000),
  date = (t) => (t ? new Date(t * 1000).toLocaleString("es-ES") : "N/D"),
  num = (n, u = "%") =>
    typeof n === "number" ? Number(n.toFixed(1)) + " " + u : "N/D";
async function api(path, method = "GET", data?: any) {
  const form = data instanceof FormData;
  const r = await fetch("/api/" + path, {
    method,
    headers: {
      "X-Nexo": "1",
      ...(!form ? { "Content-Type": "application/json" } : {}),
    },
    body: form ? data : JSON.stringify(data),
  });
  if (r.status === 401 && path !== "login") location.reload();
  const result = await r.json().catch(() => null);
  if (!r.ok)
    throw Error(
      typeof result?.detail === "string"
        ? result.detail
        : "Revisa los datos · HTTP " + r.status,
    );
  return result;
}
function form(e) {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget)) as any;
}
function Brand() {
  return (
    <div className="brand">
      <img width="35" src="/logo.svg" />
      NEXO <em>AI</em>
    </div>
  );
}
function Data({ value }: { value: any }) {
  if (
    value == null ||
    value === "" ||
    (typeof value === "object" && !Object.keys(value).length)
  )
    return <span className="muted">N/D</span>;
  if (typeof value === "object")
    return (
      <div className="data">
        {Object.entries(value).map(([k, v]) => (
          <div key={k}>
            <small>
              {(
                {
                  down: "Descarga · B/s",
                  up: "Subida · B/s",
                  read: "Lectura · B/s",
                  write: "Escritura · B/s",
                  ram: "RAM · %",
                  ram_free: "RAM disponible · bytes",
                  ram_total: "RAM total · bytes",
                  temp: "CPU · °C",
                  disk: "Ocupación · %",
                  disk_total: "Total · bytes",
                  disk_free: "Disponible · bytes",
                  uptime: "Tiempo activo · s",
                  gpu_temp: "GPU · °C",
                  power: "Potencia · W",
                  errors: "Errores · últimos 5 min",
                  cpu: "CPU · %",
                  services: "Servicios",
                  processes: "Procesos",
                  web: "Disponibilidad",
                  backups: "Copias",
                  containers: "Contenedores",
                } as any
              )[k] || k}
            </small>
            <Data value={v} />
          </div>
        ))}
      </div>
    );
  return (
    <span>
      {typeof value === "boolean" ? (value ? "Sí" : "No") : String(value)}
    </span>
  );
}
function Plot({ host, demoMode }) {
  const [days, setDays] = useState("1"),
    [points, setPoints] = useState<any[]>([]),
    [custom, setCustom] = useState<any>(),
    [metric, setMetric] = useState("cpu"),
    [error, setError] = useState("");
  useEffect(() => {
    let alive = true;
    const load = () => {
      const end = custom?.end || now(),
        start = custom?.start || end - 86400 * Number(days);
      if (!host || (days === "0" && !custom)) return;
      if (demoMode) setPoints(series(start, end));
      else
        api("history/" + host.id + "?start=" + start + "&end=" + end)
          .then((p) => {
            if (alive) {
              setPoints(p);
              setError("");
            }
          })
          .catch((e) => {
            if (alive) setError(e.message);
          });
    };
    setPoints([]);
    load();
    const id = setInterval(load, 30000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [host?.id, days, custom]);
  return (
    <article className="chart">
      <div className="row">
        <h3>Rendimiento</h3>
        <select
          aria-label="Métrica"
          value={metric}
          onChange={(e) => setMetric(e.target.value)}
        >
          {Object.entries({
            cpu: "CPU y RAM · %",
            disk: "Disco · %",
            temp: "CPU · °C",
            down: "Descarga · B/s",
            up: "Subida · B/s",
          }).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select
          value={days}
          aria-label="Periodo"
          onChange={(e) => {
            setDays(e.target.value);
            setCustom(null);
          }}
        >
          {["1", "7", "30", "0"].map((n, i) => (
            <option key={n} value={n}>
              {["24 horas", "7 días", "30 días", "Personalizado"][i]}
            </option>
          ))}
        </select>
      </div>
      {days === "0" && (
        <form
          className="row"
          onSubmit={(e) => {
            const f = form(e);
            setCustom({
              start: Date.parse(f.start) / 1000,
              end: Date.parse(f.end) / 1000,
            });
          }}
        >
          <input required name="start" type="datetime-local" />
          <input required name="end" type="datetime-local" />
          <button>Aplicar</button>
        </form>
      )}
      <div className="row legend">
        <span>{host?.name || "Sin servidor"}</span>
        <b>● {metric.toUpperCase()}</b>
        {metric === "cpu" && <i>● RAM</i>}
      </div>
      {error || !points.some((p) => p[metric] != null) ? (
        <p>{error || "Sin muestras disponibles"}</p>
      ) : (
        <ResponsiveContainer width="100%" height={210}>
          <AreaChart data={points} margin={{ top: 10, left: -17, right: 12 }}>
            <defs>
              {["#27d5fa", "#627aff"].map((c, i) => (
                <linearGradient key={i} id={"fill" + i} x2="0" y2="1">
                  <stop stopColor={c} stopOpacity=".25" />
                  <stop offset="1" stopColor={c} stopOpacity="0" />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid
              vertical={false}
              stroke="var(--line)"
              strokeDasharray="4 5"
            />
            <XAxis
              dataKey="t"
              tickFormatter={(v) =>
                new Date(v * 1000).toLocaleString(
                  "es-ES",
                  days === "1"
                    ? { hour: "2-digit", minute: "2-digit" }
                    : { month: "short", day: "numeric" },
                )
              }
              minTickGap={32}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tickFormatter={(v) => (v >= 1e6 ? v / 1e6 + "M" : v)}
              width={63}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              formatter={(value) => num(Number(value), "")}
              labelFormatter={(v) => date(v)}
              contentStyle={{
                background: "var(--card)",
                borderColor: "var(--line)",
              }}
            />
            {(metric === "cpu" ? ["cpu", "ram"] : [metric]).map((k, i) => (
              <Area
                key={k}
                dataKey={k}
                fill={"url(#fill" + i + ")"}
                stroke={i ? "#627aff" : "#27d5fa"}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      )}
    </article>
  );
}
function App() {
  const [status, setStatus] = useState<any>(),
    [d, set] = useState<any>(),
    [msg, notice] = useState(""),
    [page, go] = useState("Inicio"),
    [id, select] = useState(0),
    [open, menu] = useState(false),
    [light, theme] = useState(localStorage.theme === "light"),
    [busy, wait] = useState(false),
    [secret, show] = useState(""),
    [result, display] = useState(""),
    [file, attach] = useState<File>(),
    [time, clock] = useState(now());
  const sim = status?.demo,
    admin = status?.user?.role === "owner";
  function jump(p, h = 0) {
    go(p);
    select(h);
    menu(false);
    display("");
    show("");
    attach(undefined);
    window.scrollTo(0, 0);
  }
  async function run(fn) {
    try {
      wait(true);
      notice("");
      await fn();
    } catch (e: any) {
      notice(e.message);
    } finally {
      wait(false);
    }
  }
  async function refresh() {
    set(await api("state"));
  }
  useEffect(() => {
    run(async () => {
      const s = await api("status");
      setStatus(s);
      if (s.user) await refresh();
    });
    const t = setInterval(() => clock(now()), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (!status?.user || sim) return;
    let ws: WebSocket,
      timer,
      active = true;
    function connect() {
      ws = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/api/live",
      );
      ws.onmessage = (e) =>
        set((old) => (old ? { ...old, ...JSON.parse(e.data) } : old));
      ws.onclose = (e) => {
        if (e.code === 4401) return location.reload();
        if (active) timer = setTimeout(connect, 5000);
      };
    }
    connect();
    const interval = setInterval(
      () => refresh().catch((e) => notice(e.message)),
      30000,
    );
    return () => {
      active = false;
      ws?.close();
      clearTimeout(timer);
      clearInterval(interval);
    };
  }, [status]);
  const toast = msg && (
    <button className="toast" onClick={() => notice("")}>
      {msg}
      <X />
    </button>
  );
  const demoStart = () => {
    setStatus({ user: { name: "Demo", role: "owner" }, demo: true });
    set(demo);
  };
  if (!d)
    return (
      <div className="login">
        <article>
          <Brand />
          <Orb />
          <h2>{status?.setup ? "Configura tu espacio" : "Acceso personal"}</h2>
          <p>
            {status?.setup
              ? "Crea la cuenta propietaria con el código de instalación."
              : "Introduce tus credenciales para continuar."}
          </p>
          <form
            onSubmit={(e) => {
              const f = form(e);
              run(async () => {
                await api("login", "POST", f);
                location.reload();
              });
            }}
          >
            <input name="name" required placeholder="Usuario" />
            <input
              type="password"
              minLength={12}
              name="password"
              required
              placeholder="Contraseña · mínimo 12 caracteres"
            />
            <input
              name="code"
              type="password"
              placeholder={
                status?.setup
                  ? "Código de instalación"
                  : "Código MFA, si está activado"
              }
            />
            <button className="primary" disabled={busy}>
              {status?.setup ? "Crear cuenta" : "Entrar"}
              <ChevronRight />
            </button>
          </form>
          <button disabled={!status || busy} onClick={demoStart}>
            Explorar demostración
          </button>
        </article>
        {toast}
      </div>
    );
  const hosts = d.hosts,
    host = hosts.find((h) => h.id === id),
    fresh = (h) => h.seen && (sim ? d.time : time) - h.seen <= d.stale,
    connected = hosts.filter(fresh),
    alerts = d.incidents.filter((i) => !i.closed);
  function write(
    path,
    body?: any,
    method = "POST",
    callback?: (v: any) => void,
  ) {
    if (sim)
      return notice(
        "Demostración de solo lectura · los cambios están desactivados",
      );
    run(async () => {
      const r = await api(path, method, body);
      await refresh();
      callback?.(r);
    });
  }
  const ask = (
    <form
      className="ask"
      onSubmit={(e) => {
        const f = e.currentTarget;
        e.preventDefault();
        const data = new FormData(f);
        if (file) data.set("file", file);
        if (sim) {
          const body = String(data.get("body"));
          set({
            ...d,
            messages: [
              ...d.messages,
              { role: "user", body },
              {
                role: "assistant",
                body: "Demostración · 3 de 4 servidores conectados. Orion tiene el disco al 91 % y Nova está sin conexión.",
              },
            ],
          });
          jump("Chat");
          f.reset();
          return;
        }
        write("chat", data, "POST", () => {
          attach(undefined);
          f.reset();
          jump("Chat");
        });
      }}
    >
      <label title="Adjuntar audio, imagen, PDF o texto">
        <Paperclip />
        <input
          hidden
          type="file"
          accept="image/png,image/jpeg,image/webp,audio/*,application/pdf,text/*"
          onChange={(e) => attach(e.target.files?.[0])}
        />
      </label>
      <input
        name="body"
        placeholder={file?.name || "Pregúntale a NEXO…"}
        required={!file}
      />
      {file && (
        <button type="button" onClick={() => attach(undefined)}>
          <X />
        </button>
      )}
      {!sim && !file && <Recorder attach={attach} notice={notice} />}
      <button disabled={busy} className="primary" title="Enviar">
        {busy ? "…" : <ArrowUp />}
      </button>
    </form>
  );
  function server(h) {
    return (
      <button
        className="server"
        key={h.id}
        onClick={() => jump("Servidores", h.id)}
      >
        <span className="icon">
          <Server />
        </span>
        <div>
          <strong>{h.name}</strong>
          <small>{h.metrics.os || "N/D"}</small>
        </div>
        <small className={fresh(h) ? "ok" : "warn"}>
          ● {fresh(h) ? "En línea" : h.seen ? "Desactualizado" : "Sin datos"}
        </small>
        <ChevronRight />
      </button>
    );
  }
  function cards(list) {
    const avg = (k) => {
      const a = list
        .map((h) => h.metrics[k])
        .filter((n) => typeof n === "number");
      return a.length ? a.reduce((x, y) => x + y) / a.length : null;
    };
    return (
      <div className="cards">
        {(
          [
            [
              "Servidores",
              Server,
              list.length + " / " + (host ? 1 : hosts.length),
              "En línea",
            ],
            ["CPU", Cpu, num(avg("cpu")), "Uso medio"],
            ["Memoria RAM", MemoryStick, num(avg("ram")), "Uso medio"],
            ["Almacenamiento", HardDrive, num(avg("disk")), "Ocupación media"],
          ] as any
        ).map(([name, Icon, value, desc], i) => (
          <article key={name}>
            <div className="row">
              <span className="icon">
                <Icon />
              </span>
              {name}
            </div>
            <strong>{value}</strong>
            <small>{desc}</small>
            {i > 0 && (
              <div className="bar">
                <span style={{ width: (parseFloat(value) || 0) + "%" }} />
              </div>
            )}
          </article>
        ))}
      </div>
    );
  }
  const incidents = (rows) => (
    <>
      {rows.map((i) => (
        <div className="item" key={i.id}>
          <Bell className={i.closed ? "ok" : "warn"} />
          <div>
            {hosts.find((h) => h.id === i.host)?.name} · {i.title}
            <small>
              {date(i.created)} · {i.closed ? "Cerrada" : i.level}
            </small>
          </div>
        </div>
      ))}
      {!rows.length && <p>Sin incidencias registradas</p>}
    </>
  );
  function records() {
    const kinds =
      page === "Calendario"
        ? ["evento", "recordatorio"]
        : page === "Tareas"
          ? ["tarea", "compra"]
          : [
              "nota",
              "preferencia",
              "proyecto",
              "contacto",
              "instrucción",
              "documento",
              "tarea",
              "compra",
              "evento",
              "recordatorio",
            ];
    return (
      <article>
        <form
          className="row"
          onSubmit={(e) => {
            const el = e.currentTarget,
              f = form(e);
            write(
              "records",
              { ...f, due: f.due ? Date.parse(f.due) / 1000 : null },
              "POST",
              () => el.reset(),
            );
          }}
        >
          <select name="kind">
            {kinds.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <input name="body" required placeholder="Añadir contenido" />
          <input
            type="datetime-local"
            name="due"
            required={page === "Calendario"}
          />
          <button className="primary">
            <Plus />
            Añadir
          </button>
        </form>
        {d.records
          .filter((r) => kinds.includes(r.kind))
          .sort((a, b) => (page === "Calendario" ? a.due - b.due : b.id - a.id))
          .map((r) => (
            <div className="item" key={r.id}>
              <button
                title="Completar o archivar"
                onClick={() =>
                  write("records/" + r.id, { ...r, done: !r.done }, "PUT")
                }
              >
                {r.done ? <Check /> : "○"}
              </button>
              <div className={r.done ? "muted" : ""}>
                {r.body}
                <small>
                  {r.kind} {r.due ? date(r.due) : ""}
                </small>
              </div>
              <button
                title="Editar"
                onClick={() => {
                  const body = prompt("Contenido", r.body);
                  if (body) write("records/" + r.id, { ...r, body }, "PUT");
                }}
              >
                <Pencil />
              </button>
              <button
                title="Eliminar"
                onClick={() =>
                  confirm("¿Eliminar registro?") &&
                  write("records/" + r.id, null, "DELETE")
                }
              >
                <Trash2 />
              </button>
            </div>
          ))}
        {page === "Memoria" && !sim && (
          <a href="/api/export">Descargar memoria e historial JSON</a>
        )}
        {page === "Calendario" && tool("agenda")}
      </article>
    );
  }
  function tool(name) {
    return (
      <form
        className="row"
        onSubmit={(e) => {
          const f = form(e);
          if (sim) return notice("Sin conexión externa en demo");
          run(async () =>
            display(
              await api("tools/" + name + "?q=" + encodeURIComponent(f.q)),
            ),
          );
        }}
      >
        <input name="q" placeholder={"Consulta · " + name} />
        <button>Consultar</button>
      </form>
    );
  }
  function settings() {
    const voice = page === "Voz",
      cfg = d.config;
    return (
      <article>
        <form onSubmit={(e) => write("config", { ...cfg, ...form(e) }, "PUT")}>
          {voice ? (
            <>
              <label>
                Voz de OpenAI
                <input name="voice" defaultValue={cfg.voice} />
              </label>
              <label>
                Notas de voz en mensajería
                <select name="speak" defaultValue={cfg.speak}>
                  <option value="0">Desactivadas</option>
                  <option value="1">Activadas</option>
                </select>
              </label>
            </>
          ) : (
            <>
              <label>
                Proveedor
                <select name="provider" defaultValue={cfg.provider}>
                  {[
                    "local",
                    "ollama",
                    "openai",
                    "anthropic",
                    "gemini",
                    "compatible",
                  ].map((k) => (
                    <option value={k} key={k}>
                      {k === "local" ? "Solo comandos" : k}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Identificador del modelo
                <input name="model" defaultValue={cfg.model} />
              </label>
              <label>
                Personalidad
                <textarea name="personality" defaultValue={cfg.personality} />
              </label>
            </>
          )}
          <button className="primary">
            <Save />
            Guardar
          </button>
        </form>
      </article>
    );
  }
  function detail(h) {
    const m = h.metrics;
    return (
      <>
        <button onClick={() => jump("Servidores")}>
          ← Todos los servidores
        </button>
        <article>
          <h2>{h.name}</h2>
          <p className={fresh(h) ? "ok" : "warn"}>
            {fresh(h) ? "Conectado" : "Datos desactualizados o no disponibles"}{" "}
            · {date(h.seen)}
          </p>
        </article>
        {cards(fresh(h) ? [h] : [])}
        <Plot host={h} demoMode={sim} />
        <article>
          <h3>Incidencias</h3>
          {incidents(d.incidents.filter((i) => i.host === h.id))}
        </article>
        {admin && (
          <article>
            <h3>Acciones y permisos</h3>
            <p>
              Solo están disponibles las acciones autorizadas también en el
              agente.
            </p>
            {(m.actions || []).map((k) => (
              <div className="item" key={k}>
                <label>
                  <input
                    type="checkbox"
                    checked={h.allowed.includes(k)}
                    onChange={(e) =>
                      write(
                        "hosts/" + h.id,
                        {
                          name: h.name,
                          allowed: e.target.checked
                            ? [...h.allowed, k]
                            : h.allowed.filter((v) => v !== k),
                        },
                        "PUT",
                      )
                    }
                  />
                  {k}
                </label>
                <button
                  disabled={!h.allowed.includes(k) || !fresh(h)}
                  onClick={() =>
                    write("hosts/" + h.id + "/jobs", { action: k })
                  }
                >
                  Proponer
                </button>
              </div>
            ))}
            {d.jobs
              .filter((j) => j.host === h.id)
              .map((j) => (
                <div className="item" key={j.id}>
                  <div>
                    #{j.id} {j.action} · {j.state}
                    <pre>{j.result}</pre>
                  </div>
                  {j.state === "pending" && (
                    <button
                      onClick={() =>
                        confirm(
                          "¿Ejecutar " + j.action + " en " + h.name + "?",
                        ) &&
                        write("jobs/" + j.id + "/confirm", { action: j.action })
                      }
                    >
                      Confirmar
                    </button>
                  )}
                </div>
              ))}
            <button
              onClick={() =>
                confirm("¿Revocar el token de " + h.name + "?") &&
                write("hosts/" + h.id, null, "DELETE")
              }
            >
              Revocar agente
            </button>
          </article>
        )}
        <article>
          <h3>Última muestra · {date(h.seen)}</h3>
          <Data value={m} />
        </article>
      </>
    );
  }
  function content() {
    switch (page) {
      case "Inicio":
        return (
          <>
            <article className="hero">
              <Orb />
              <div className="eyebrow">
                <Radio size={16} /> NEXO AI ·{" "}
                {sim ? "SIMULACIÓN" : "ASISTENTE PERSONAL"}
              </div>
              <h1>
                Hola, {status.user.name}
                <em>.</em>
              </h1>
              <p>
                {hosts.length
                  ? connected.length +
                    " de " +
                    hosts.length +
                    " servidores en línea. " +
                    (alerts.length
                      ? alerts.length + " alertas activas."
                      : "Sin alertas activas.")
                  : "Vincula tu primer servidor para ver sus métricas."}
              </p>
              {admin && ask}
            </article>
            {cards(connected)}
            <div className="split">
              <Plot host={connected[0] || hosts[0]} demoMode={sim} />
              <article>
                <div className="row">
                  <h3>Servidores</h3>
                  <button className="link" onClick={() => jump("Servidores")}>
                    Ver todos <ChevronRight />
                  </button>
                </div>
                {hosts.slice(0, 4).map(server)}
                {!hosts.length && <p>Sin servidores vinculados</p>}
              </article>
            </div>
            <article>
              <h3>Alertas activas</h3>
              {incidents(alerts)}
            </article>
          </>
        );
      case "Chat":
        return (
          <article>
            <div className="row">
              <h3>Conversación · {d.config.model || "Comandos"}</h3>
              <button
                onClick={() =>
                  confirm("¿Borrar todo el historial?") &&
                  write("messages", null, "DELETE")
                }
              >
                Borrar historial
              </button>
            </div>
            <p>Prueba /estado, /tareas, /nota texto o /accion ID nombre</p>
            {d.messages.map((m, i) => (
              <div className={"bubble " + m.role} key={i}>
                <small>
                  {m.role === "user" ? "Tú" : "NEXO"} · {m.channel || "Demo"}
                </small>
                {m.body}
                {!sim && m.role === "assistant" && (
                  <button
                    title="Escuchar"
                    onClick={() =>
                      run(() => new Audio("/api/voice/" + m.id).play())
                    }
                  >
                    <Volume2 />
                  </button>
                )}
              </div>
            ))}
            {ask}
          </article>
        );
      case "Servidores":
        return host ? (
          detail(host)
        ) : (
          <article>
            {admin && (
              <form
                className="row"
                onSubmit={(e) =>
                  write("hosts", form(e), "POST", (r) => show(r.pair))
                }
              >
                <input required name="name" placeholder="Nombre del servidor" />
                <button className="primary">
                  <Plus />
                  Vincular agente
                </button>
              </form>
            )}
            {secret && (
              <p>
                Código de un solo uso · 10 min <code>{secret}</code>
              </p>
            )}
            {hosts.map(server)}
          </article>
        );
      case "Estadísticas":
        return (
          <>
            {hosts.map((h) => (
              <Plot key={h.id} host={h} demoMode={sim} />
            ))}
          </>
        );
      case "Red":
      case "Almacenamiento":
      case "Docker":
      case "Servicios":
        return hosts.map((h) => (
          <article key={h.id}>
            <h3>{h.name}</h3>
            <p>
              {fresh(h) ? "Último informe" : "Desactualizado / N/D"} ·{" "}
              {date(h.seen)}
            </p>
            <Data
              value={Object.fromEntries(
                (
                  {
                    Red: ["down", "up", "web"],
                    Almacenamiento: [
                      "disk",
                      "disk_free",
                      "disk_total",
                      "read",
                      "write",
                      "smart",
                      "backups",
                    ],
                    Docker: ["containers"],
                    Servicios: ["services", "vms"],
                  }[page] || []
                ).map((k) => [k, h.metrics[k]]),
              )}
            />
          </article>
        ));
      case "Alertas":
        return (
          <>
            <article>{incidents(d.incidents)}</article>
            {admin && (
              <article>
                <h3>Política global</h3>
                <form
                  className="gridform"
                  onSubmit={(e) => {
                    const f = form(e);
                    write(
                      "policy",
                      Object.fromEntries(
                        Object.entries(d.policy).map(([k, v]) => [
                          k,
                          typeof v === "boolean" ? !!f[k] : f[k],
                        ]),
                      ),
                      "PUT",
                    );
                  }}
                >
                  {Object.entries(d.policy).map(([k, v]) => (
                    <label key={k}>
                      {(
                        {
                          cpu: "CPU %",
                          ram: "RAM %",
                          disk: "Disco %",
                          temp: "Temperatura °C",
                          errors: "Errores",
                          start: "Inicio (h)",
                          end: "Fin (h)",
                          anomalies: "Detectar anomalías",
                          cooldown: "Espera (min)",
                          priority: "Prioridad",
                        } as any
                      )[k] || k}
                      {typeof v === "boolean" ? (
                        <input name={k} type="checkbox" defaultChecked={v} />
                      ) : k === "priority" ? (
                        <select name={k} defaultValue={String(v)}>
                          <option>alta</option>
                          <option>media</option>
                          <option>baja</option>
                        </select>
                      ) : (
                        <input
                          name={k}
                          type="number"
                          defaultValue={String(v)}
                        />
                      )}
                    </label>
                  ))}
                  <button>Guardar</button>
                </form>
              </article>
            )}
          </>
        );
      case "Memoria":
      case "Tareas":
      case "Calendario":
        return records();
      case "Voz":
      case "Inteligencia artificial":
        return settings();
      case "Automatizaciones":
        return (
          <article>
            <form className="row" onSubmit={(e) => write("rules", form(e))}>
              <input
                required
                name="text"
                placeholder="cada día a las 08:00 resumen"
              />
              <button>Crear</button>
            </form>
            <p>
              También puedes usar “disk&gt;90 Revisar disco”, “backup Copia
              finalizada” o “08:00 tareas”.
            </p>
            {d.rules.map((r) => (
              <div className="item" key={r.id}>
                <div>
                  {r.trigger} · {r.body}
                </div>
                <button onClick={() => write("rules/" + r.id, null, "DELETE")}>
                  <Trash2 />
                </button>
              </div>
            ))}
          </article>
        );
      case "Integraciones":
        return (
          <>
            <article>
              <h3>Canales configurados</h3>
              <Data value={d.channels} />
            </article>
            {d.plugins.map((p) => (
              <article key={p.name}>
                <div className="row">
                  <h3>
                    /{p.name} · {p.description}
                  </h3>
                  <button
                    onClick={() =>
                      write(
                        "plugins/" + p.name + "?enabled=" + !p.enabled,
                        null,
                        "PUT",
                      )
                    }
                  >
                    {p.enabled ? "Desactivar" : "Activar"}
                  </button>
                </div>
                <small>
                  {p.permissions.join(", ")} · {p.config.join(", ")}
                </small>
                {p.enabled && tool(p.name)}
              </article>
            ))}
          </>
        );
      case "Dispositivos":
        return (
          <article>
            <h3>Home Assistant</h3>
            {tool("casa")}
          </article>
        );
      case "Consumo":
        return (
          <article>
            <h3>Últimas 100 solicitudes · solo generación de texto</h3>
            {(d.usage || [])
              .filter((m) => m.model)
              .map((m) => (
                <div key={m.id} className="item">
                  {date(m.created)} · {m.model} · {num(m.tokens, "tokens")} ·{" "}
                  {m.cost == null ? "Coste N/D" : m.cost.toFixed(6) + " USD"}
                </div>
              ))}
            <small>Los precios se configuran en MODEL_PRICES.</small>
          </article>
        );
      case "Registros":
        return (
          <article>
            {d.logs.map((l) => (
              <div key={l.id} className="item">
                <small>{date(l.created)}</small>
                {l.event}
              </div>
            ))}
          </article>
        );
      case "Seguridad":
        return (
          <>
            <article>
              <h3>Observadores</h3>
              <form className="row" onSubmit={(e) => write("users", form(e))}>
                <input required name="name" placeholder="Usuario" />
                <input
                  name="password"
                  type="password"
                  required
                  minLength={12}
                  placeholder="Contraseña"
                />
                <button>Añadir</button>
              </form>
              {d.users.map((u) => (
                <div className="item" key={u.id}>
                  <div>
                    {u.name} · {u.role}
                  </div>
                  {u.role !== "owner" && (
                    <button
                      onClick={() => write("users/" + u.id, null, "DELETE")}
                    >
                      Eliminar
                    </button>
                  )}
                </div>
              ))}
            </article>
            <article>
              <h3>Doble factor TOTP</h3>
              <form
                onSubmit={(e) => {
                  const f = form(e);
                  write("mfa", { ...f, name: secret || "new" }, "POST", (r) =>
                    r?.secret ? show(r.secret) : location.reload(),
                  );
                }}
              >
                <input
                  name="password"
                  required
                  type="password"
                  placeholder="Contraseña"
                />
                {secret && <code>{secret}</code>}
                {(secret || status.user.mfa) && (
                  <input
                    name="code"
                    required
                    placeholder="Código de la aplicación"
                  />
                )}
                <button>
                  {status.user.mfa
                    ? "Desactivar"
                    : secret
                      ? "Confirmar"
                      : "Generar clave"}
                </button>
              </form>
            </article>
            <article>
              <h3>Sesiones</h3>
              {d.sessions.map((r) => (
                <div key={r.id} className="item">
                  Usuario #{r.user} · {date(r.created)}
                  <button
                    onClick={() => write("sessions/" + r.id, null, "DELETE")}
                  >
                    Revocar
                  </button>
                </div>
              ))}
            </article>
          </>
        );
    }
  }
  return (
    <div className={light ? "app light" : "app"}>
      <aside className={open ? "open" : ""}>
        <Brand />
        <div className="nav">
          {sections.map(([title, ...links]) => (
            <section key={title}>
              <small>{title}</small>
              {links
                .filter(
                  ([k]) =>
                    admin ||
                    (["GENERAL", "INFRAESTRUCTURA"].includes(title) &&
                      k !== "Chat"),
                )
                .map(([k, I]) => (
                  <button
                    key={k}
                    className={page === k ? "active" : ""}
                    onClick={() => jump(k)}
                  >
                    <I />
                    {k}
                    {k === "Alertas" && alerts.length > 0 && (
                      <b>{alerts.length}</b>
                    )}
                  </button>
                ))}
            </section>
          ))}
        </div>
        <button
          className="account"
          onClick={() =>
            sim
              ? location.reload()
              : run(async () => {
                  await api("logout", "POST");
                  location.reload();
                })
          }
        >
          <span>{status.user.name[0]}</span>
          {sim ? "Salir de la demo" : status.user.name}
          <LogOut />
        </button>
      </aside>
      {open && <div className="veil" onClick={() => menu(false)} />}
      <main>
        <header>
          <button className="mobile" onClick={() => menu(true)}>
            <Menu />
          </button>
          <h3>{page === "Inicio" ? "Centro de control" : page}</h3>
          {sim && <strong className="badge">DEMO</strong>}
          <span className="clock">
            <Clock />
            {new Date(time * 1000).toLocaleTimeString("es-ES")}
          </span>
          <button
            aria-label="Cambiar tema"
            onClick={() => {
              localStorage.theme = light ? "dark" : "light";
              theme(!light);
            }}
          >
            {light ? <Moon /> : <Sun />}
          </button>
          <button aria-label="Ver alertas" onClick={() => jump("Alertas")}>
            <Bell />
            {!!alerts.length && <em>•</em>}
          </button>
        </header>
        <div className="body" key={page + id}>
          {!hosts.length &&
            [
              "Servicios",
              "Red",
              "Estadísticas",
              "Docker",
              "Almacenamiento",
            ].includes(page) && <p>Sin agentes vinculados.</p>}
          {content()}
          {result && (
            <article>
              <pre>{result}</pre>
            </article>
          )}
        </div>
      </main>
      {toast}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
