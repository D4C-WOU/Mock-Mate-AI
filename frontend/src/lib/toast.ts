import { toast as sonnerToast } from "sonner";

export function toast(message: string, options?: any) {
  return sonnerToast(message, options);
}

export function success(message: string, options?: any) {
  return sonnerToast.success(message, options);
}

export function error(message: string, options?: any) {
  return sonnerToast.error(message, options);
}

export function warning(message: string, options?: any) {
  return sonnerToast.warning(message, options);
}
