const time = Math.floor(Date.now() / 1000);
export const demo = {
  time,
  stale: 150,
  hosts: ["Atlas", "Orion", "Vega", "Nova"].map((name, i) => ({
    id: i + 1,
    name,
    seen: i === 3 ? time - 600 : time,
    allowed: [],
    metrics: {
      os: [
        "Ubuntu Server 24.04",
        "Proxmox VE",
        "Raspberry Pi OS",
        "Windows Server",
      ][i],
      ram: [52, 68, 33, 40][i],
      cpu: [28, 45, 17, 50][i],
      temp: 48 + i * 4,
      disk: [62, 91, 36, 45][i],
      up: 1800000 + i * 500000,
      down: 7400000 + i * 500000,
      services: ["ssh", "nginx"],
      containers: { proxy: { state: "running" }, redis: { state: "running" } },
      cores: 8,
      uptime: 238930,
    },
  })),
  incidents: [
    {
      id: 1,
      title: "Disco al 91 %",
      host: 2,
      created: time - 420,
      level: "alta",
    },
    {
      id: 2,
      title: "Sin conexión",
      host: 4,
      created: time - 600,
      level: "alta",
    },
  ],
  records: [
    { id: 1, kind: "tarea", body: "Revisar el almacenamiento de Orion" },
    { id: 2, kind: "evento", body: "Revisión del proyecto", due: time + 3600 },
  ],
  messages: [],
  rules: [{ id: 1, trigger: "08:00", body: "resumen" }],
  jobs: [],
  logs: [],
  users: [],
  sessions: [],
  plugins: [],
  channels: {},
  policy: { cpu: 90, disk: 90, ram: 90, temp: 85 },
  config: {
    provider: "local",
    model: "",
    voice: "alloy",
    speak: "0",
    personality: "NEXO AI",
  },
};
export function series(start, end) {
  return Array.from({ length: 120 }, (_, i) => ({
    t: start + ((end - start) * i) / 119,
    cpu:
      30 +
      9 * Math.sin(i / 6) +
      7 * Math.cos(i / 2) +
      4 * Math.sin(i * 7) +
      (i % 31 === 0 ? 20 : 0),
    ram: 51 + 7 * Math.cos(i / 9) + 3 * Math.sin(i / 2),
    disk: 60 + i / 50,
    temp: 50 + 8 * Math.sin(i / 4),
    down: 7e6 + 4e6 * Math.sin(i / 4),
    up: 2e6 + 1e6 * Math.sin(i / 8),
  }));
}
