import type { Metadata } from "next";
import "./globals.css";
import LayoutWrapper from "./components/LayoutWrapper";
import Footer from "./components/Footer";
import { ToastContainer } from "react-toastify";
import "react-toastify/dist/ReactToastify.css";

export const metadata: Metadata = {
  title: "FreshScoop",
  description: "Your personalized news feed",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full">
      <body className="flex flex-col min-h-screen font-sans">
        <LayoutWrapper>
          {children}
        </LayoutWrapper>
        <Footer />
        <ToastContainer position="bottom-right" autoClose={3000} />
      </body>
    </html>
  );
}
