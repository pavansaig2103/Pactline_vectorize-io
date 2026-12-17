import './globals.css';
import type { Metadata } from 'next';
export const metadata: Metadata={title:'PACTLINE — Client Memory Intelligence',description:'Never lose a client conversation. Never forget a promise.'};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
