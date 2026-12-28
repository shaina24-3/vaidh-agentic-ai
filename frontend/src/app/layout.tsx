import type { Metadata } from "next";
import { Geist, Geist_Mono, Source_Serif_4 } from "next/font/google";
import { Suspense } from "react";
import { Shell } from "@/components/shell";
import "./globals.css";

const body = Geist({ variable: "--font-body", subsets: ["latin"] });
const code = Geist_Mono({ variable: "--font-code", subsets: ["latin"] });
const head = Source_Serif_4({ variable: "--font-head", subsets: ["latin"] });
export const metadata: Metadata = { title: "VAIDH · Mehta & Rao Legal", description: "Agentic matter intelligence workspace" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${body.variable} ${code.variable} ${head.variable} antialiased`}>
      <body><Suspense><Shell>{children}</Shell></Suspense></body>
    </html>
  );
}
