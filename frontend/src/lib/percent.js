/** A rate as text. A missing rate is never 0. */
export const percent = (rate) => (rate == null ? "Not available" : `${(100 * rate).toFixed(1)}%`);
