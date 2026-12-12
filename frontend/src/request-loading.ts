let pending = 0;
let writes = 0;
const listeners = new Set<() => void>();
export const pendingRequests = () => pending;
export const pendingWrites = () => writes;
export const subscribeRequests = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};
export function beginRequest(write = false) {
  pending++;
  if (write) writes++;
  listeners.forEach((listener) => listener());
  let finished = false;
  return () => {
    if (finished) return;
    finished = true;
    pending--;
    if (write) writes--;
    listeners.forEach((listener) => listener());
  };
}
