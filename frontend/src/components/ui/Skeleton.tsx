export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="cl-skeleton" role="status" aria-busy="true">
      <span className="cl-sr-only">Loading…</span>
      {Array.from({ length: lines }, (_, index) => <div className="cl-skeleton__bar" key={index} aria-hidden="true" />)}
    </div>
  );
}
