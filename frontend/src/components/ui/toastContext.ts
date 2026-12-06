import { createContext } from "react";
import type { AlertTone } from "./Alert";

export type ToastInput = { message: string; tone?: AlertTone; title?: string };

export const ToastContext = createContext<((toast: ToastInput) => void) | null>(null);
