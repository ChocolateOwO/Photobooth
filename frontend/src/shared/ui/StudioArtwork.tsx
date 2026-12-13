/** Local vector artwork. Never uses guest photos or external image services. */
export function StudioArtwork({ className }: { className?: string | undefined }) {
  return <svg className={className} viewBox="0 0 640 480" fill="none" aria-hidden="true" focusable="false">
    <ellipse cx="328" cy="418" rx="229" ry="28" fill="#34263c" opacity=".08" />
    <circle cx="330" cy="228" r="190" fill="#eadfcb" /><circle cx="330" cy="228" r="158" stroke="#c9b89d" strokeDasharray="3 10" />
    <g transform="rotate(-13 185 235)"><rect x="78" y="100" width="202" height="280" rx="13" fill="#fffdf6" stroke="#dfd1bd" strokeWidth="2" /><path d="M94 117h170v206H94z" fill="#31564b" /><circle cx="224" cy="155" r="21" fill="#e8c983" /><path d="m94 282 55-86 45 64 35-37 35 60v40H94z" fill="#78917a" /><path d="m94 309 91-64 79 64v14H94z" fill="#b1b493" /><path d="M131 349h94" stroke="#dbceba" strokeWidth="5" strokeLinecap="round" /></g>
    <g transform="rotate(12 447 261)"><rect x="390" y="100" width="128" height="302" rx="11" fill="#fffdf6" stroke="#dfd1bd" strokeWidth="2" /><rect x="403" y="114" width="102" height="78" rx="3" fill="#c87856" /><path d="M435 157c-18-22-43 6 19 24 62-18 37-46 19-24l-19 20z" fill="#efd0ae" /><rect x="403" y="202" width="102" height="78" rx="3" fill="#83718b" /><path d="m454 214 7 18 19 1-15 12 5 18-16-11-16 11 5-18-15-12 19-1z" fill="#e8d1a5" /><rect x="403" y="290" width="102" height="78" rx="3" fill="#45665d" /><path d="M425 327h18l7-10h15l7 10h17v28h-64z" fill="#d8d5b3" /><circle cx="457" cy="339" r="11" stroke="#45665d" strokeWidth="5" /></g>
    <g><rect x="212" y="190" width="240" height="166" rx="30" fill="#b95a3c" /><path d="M212 241h240v66H212z" fill="#814632" /><path d="M275 190l16-27h74l16 27" fill="#b95a3c" /><rect x="243" y="208" width="39" height="16" rx="6" fill="#f2d9b5" /><circle cx="340" cy="275" r="67" fill="#e9d0a5" /><circle cx="340" cy="275" r="54" fill="#344e47" /><circle cx="340" cy="275" r="39" stroke="#a4b0a1" strokeWidth="2" /><circle cx="340" cy="275" r="23" fill="#243b35" /><circle cx="328" cy="260" r="10" fill="#eff1dd" opacity=".65" /><circle cx="420" cy="216" r="6" fill="#e9d0a5" /></g>
    <g fill="#ba8f48"><path d="m120 73 5 13 13 5-13 5-5 13-5-13-13-5 13-5z" /><path d="m539 244 4 10 10 4-10 4-4 10-4-10-10-4 10-4z" /><path d="m351 67 4 10 10 4-10 4-4 10-4-10-10-4 10-4z" /></g>
    <g stroke="#967b4c" strokeWidth="2"><path d="m102 378 8-13m-15 2 15 8M552 136v18m-9-9h18" /><circle cx="548" cy="339" r="5" /><circle cx="210" cy="65" r="3" /></g>
  </svg>
}
export function StudioMark() {
  return <svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true"><path d="M3 7h5l2-3h4l2 3h5v13H3z" strokeLinejoin="round" /><circle cx="12" cy="13" r="4" /><path d="M17 10h1" /></svg>
}
