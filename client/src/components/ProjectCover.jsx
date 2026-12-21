import React, { useEffect, useState } from "react";

/** The top of the application's first page. The server makes it once per revision; until then the box keeps its place. */
export default function ProjectCover(props) {
  return <Cover key={props.item.id + props.item.revision} {...props} />;
}

function Cover({ item, alt, large = false }) {
  const [tries, setTries] = useState(0);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    if (ready || tries === 0 || tries > 20) return undefined;
    const timer = setTimeout(() => setTries((n) => n + 1), Math.min(1500 + tries * 700, 8000));
    return () => clearTimeout(timer);
  }, [tries, ready]);
  const src = `/design/api/app-projects/${encodeURIComponent(item.id)}/cover.jpg?revision=${encodeURIComponent(item.revision)}&n=${tries}`;
  return <span className={"thumb project-cover" + (large ? " is-large" : "")} data-look="content" data-ready={ready || undefined}>
    <img key={src} src={src} alt={alt} loading={large ? "eager" : "lazy"} onLoad={() => setReady(true)} onError={() => setTries((n) => n + 1)} />
  </span>;
}
