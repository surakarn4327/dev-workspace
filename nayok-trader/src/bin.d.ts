/** Binary files bundled as data URLs. */
declare module '*.bin?inline' {
  const url: string;
  export default url;
}
