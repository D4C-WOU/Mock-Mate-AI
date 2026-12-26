"use client";

import { ToasterComponent } from "@/components/ui/sonner";
import { AuthProvider } from "@/context/AuthContext";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      {children}
      <ToasterComponent />
    </AuthProvider>
  );
}
