'use client';

import { usePathname } from 'next/navigation';
import Header from './Header';

export default function LayoutWrapper({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isHomePage = pathname === '/';
  
  return (
    <>
      {!isHomePage && <Header />}
      <main className="flex-grow">
        {children}
      </main>
    </>
  );
} 