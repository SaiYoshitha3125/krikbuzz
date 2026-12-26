import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import { useAppStore } from "../lib/store";

export function ToastContainer() {
  const toasts = useAppStore((s) => s.toasts);

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            className={`glass-panel pointer-events-auto flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-medium shadow-xl ${
              t.variant === "success"
                ? "border-emerald-500/40 text-lime-300"
                : t.variant === "error"
                  ? "border-red-500/40 text-red-300"
                  : "border-white/15 text-slate-200"
            }`}
          >
            {t.variant === "success" ? (
              <CheckCircle2 className="h-4 w-4 text-lime-400" />
            ) : t.variant === "error" ? (
              <AlertCircle className="h-4 w-4 text-red-400" />
            ) : (
              <Info className="h-4 w-4 text-sky-400" />
            )}
            <span>{t.title}</span>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
