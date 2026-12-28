import type { ReactNode } from "react";

const Svg = ({ children, size = 24 }: { children: ReactNode; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);

/** The mark: calm water behind the wall, and one line breaking over it. */
export const Mark = ({ size = 28 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M3 26.5h26" stroke="#4a5cab" strokeWidth="2.4" /><path d="M3 20.5h26" stroke="#7a8fdc" strokeWidth="2.4" />
    <path d="M3 14.500h9c3.400 0 4-8.500 8-8.500 3 0 3.500 4 1.400 5.100" stroke="#eef2ff" strokeWidth="2.600" />
  </svg>
);
export const HomeIcon = () => <Svg><path d="M4 18.500h16" /><path d="M4 14.500c2.700 0 2.700-3 5.300-3s2.700 3 5.400 3 2.600-3 5.300-3" /><path d="M8 7.500h8" /></Svg>;
export const ChartIcon = () => <Svg><path d="M7 4v3M7 15v5M17 4v5M17 16v4" /><rect x="4.500" y="7" width="5" height="8" rx="1.200" /><rect x="14.500" y="9" width="5" height="7" rx="1.200" fill="currentColor" /></Svg>;
export const BotIcon = () => <Svg><path d="M12 4v7" /><path d="M7.200 6.800a7.500 7.500 0 1 0 9.600 0" /></Svg>;
export const Pause = () => <Svg size={20}><path d="M8.500 5.500v13M15.500 5.500v13" strokeWidth={2.600} /></Svg>;
export const Play = () => <Svg size={20}><path d="M8 5.500 18 12 8 18.500Z" fill="currentColor" /></Svg>;
export const Back = () => <Svg><path d="m14.500 5.500-6.500 6.500 6.500 6.500" /></Svg>;
export const Next = () => <Svg size={18}><path d="m9.500 6 6 6-6 6" /></Svg>;
export const Close = () => <Svg><path d="m6.500 6.500 11 11M17.500 6.500l-11 11" /></Svg>;
export const Alert = () => <Svg size={20}><path d="M12 8v5M12 16.500v.01" strokeWidth={2.200} /><circle cx="12" cy="12" r="9" /></Svg>;
export const Up = () => <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M7 2.500 12 9.500H2Z" fill="currentColor" /></svg>;
export const Down = () => <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M7 11.500 12 4.500H2Z" fill="currentColor" /></svg>;
