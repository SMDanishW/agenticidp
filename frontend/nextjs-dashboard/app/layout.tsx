import type { Metadata } from "next";
import "./globals.css";
import Navbar from "@/components/Navbar";

export const metadata: Metadata = {
  title: "AgenticIDP",
  description: "Self-Healing Multi-Agent Document Intelligence Platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col">
        <Navbar />
        <main className="flex-1 p-6 max-w-6xl mx-auto w-full">{children}</main>
      </body>
    </html>
  );
}
