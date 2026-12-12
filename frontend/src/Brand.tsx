const mark = new URL('./mark.svg', import.meta.url).href;
export function Brand() {
  return (
    <span className="brand" lang="en">
      <img src={mark} width="34" height="34" alt="" />
      WorthPath
    </span>
  );
}
