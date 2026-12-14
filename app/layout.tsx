import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "BEAD_IT Executive Command Center",
  description: "Synthetic Phase 2 executive portfolio dashboard",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
