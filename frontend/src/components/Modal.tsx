import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

type Props = { title: string; close: () => void; children: ReactNode };

export function Modal({ title, close, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return <dialog ref={ref} aria-label={title} onCancel={close}
    onClick={event => { if (event.target === ref.current) close(); }}>
    <div className="modal-body">
      <button className="close" onClick={close} aria-label="Close"><X size={18}/></button>
      <h2>{title}</h2>
      {children}
    </div>
  </dialog>;
}
