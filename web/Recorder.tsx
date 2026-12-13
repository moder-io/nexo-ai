import { useEffect, useRef, useState } from "react";
import { Mic, Square } from "lucide-react";
export default function Recorder({ attach, notice }) {
  const ref = useRef<MediaRecorder | null>(null);
  const [active, toggle] = useState(false);
  useEffect(
    () => () => {
      if (ref.current) {
        ref.current.ondataavailable = null;
        ref.current.stream.getTracks().forEach((track) => track.stop());
      }
    },
    [],
  );
  async function record() {
    if (ref.current?.state === "recording") {
      ref.current.stop();
      return;
    }
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const r = new MediaRecorder(stream);
      ref.current = r;
      r.ondataavailable = (e) => {
        if (e.data.size)
          attach(
            new File(
              [e.data],
              "nota." + (e.data.type.includes("mp4") ? "mp4" : "webm"),
              { type: e.data.type },
            ),
          );
      };
      r.onstop = () => {
        r.stream.getTracks().forEach((track) => track.stop());
        toggle(false);
      };
      r.start();
      toggle(true);
      setTimeout(() => {
        if (r.state === "recording") r.stop();
      }, 90000);
    } catch {
      stream?.getTracks().forEach((track) => track.stop());
      notice(
        "No se pudo acceder al micrófono. Comprueba HTTPS y los permisos.",
      );
    }
  }
  return (
    <button
      type="button"
      className={active ? "warn" : ""}
      title={active ? "Detener grabación" : "Grabar audio · hasta 90 s"}
      onClick={record}
    >
      {active ? <Square /> : <Mic />}
    </button>
  );
}
