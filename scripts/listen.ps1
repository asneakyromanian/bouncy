# Records what the computer plays (not the microphone): powershell -File listen.ps1 OUT.f32 SECONDS
# OUT.f32 = 32-bit float samples; OUT.f32.json = rate, channels and the clock time (ms, as Date.now()) of the first sample.
param([string]$Out, [double]$Seconds = 35)
Add-Type -TypeDefinition @'
using System; using System.IO; using System.Collections.Generic; using System.Diagnostics; using System.Runtime.InteropServices; using System.Threading;
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class Enumerator {}
[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IEnumerator { void EnumAudioEndpoints(int f, int m, out IntPtr c); void GetDefaultAudioEndpoint(int flow, int role, out IDevice d); }
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IDevice { void Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IClient {
  void Initialize(int mode, int flags, long dur, long per, IntPtr fmt, IntPtr session); void GetBufferSize(out uint n); void GetStreamLatency(out long l); void GetCurrentPadding(out uint n);
  [PreserveSig] int IsFormatSupported(int mode, IntPtr f, IntPtr c); void GetMixFormat(out IntPtr f); void GetDevicePeriod(out long a, out long b); void Start(); void Stop(); void Reset(); void SetEventHandle(IntPtr h); void GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[ComImport, Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface ICapture { void GetBuffer(out IntPtr d, out uint n, out uint flags, out ulong pos, out ulong qpc); void ReleaseBuffer(uint n); void GetNextPacketSize(out uint n); }
public static class Loopback {
  public static string Record(string path, double seconds) {
    IDevice dev; object o; IntPtr f; ((IEnumerator)new Enumerator()).GetDefaultAudioEndpoint(0, 1, out dev);
    Guid ic = typeof(IClient).GUID, cc = typeof(ICapture).GUID; dev.Activate(ref ic, 23, IntPtr.Zero, out o); IClient c = (IClient)o; c.GetMixFormat(out f);
    int ch = Marshal.ReadInt16(f, 2), rate = Marshal.ReadInt32(f, 4), bits = Marshal.ReadInt16(f, 14); if (bits != 32) throw new Exception("the output is not 32-bit float");
    c.Initialize(0, 0x20000, 5000000, 0, f, IntPtr.Zero); c.GetService(ref cc, out o); ICapture cap = (ICapture)o;
    double shift = (DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds - Stopwatch.GetTimestamp() * 1000.0 / Stopwatch.Frequency;
    float[] all = new float[(int)(rate * (seconds + 2)) * ch]; double first = -1; long next = 0; int gaps = 0; c.Start(); Stopwatch w = Stopwatch.StartNew();
    while (w.Elapsed.TotalSeconds < seconds) {
      Thread.Sleep(10); uint size; cap.GetNextPacketSize(out size);
      while (size > 0) {
        IntPtr d; uint n, fl; ulong pos, q; cap.GetBuffer(out d, out n, out fl, out pos, out q); double t = q / 10000.0; if (first < 0) first = t;
        long at = (long)((t - first) * rate / 1000); if (Math.Abs(at - next) > rate / 50) { gaps++; next = Math.Max(at, next); }   // silence sends nothing: keep its place in time
        if ((fl & 2) == 0 && (next + n) * ch <= all.Length) Marshal.Copy(d, all, (int)next * ch, (int)n * ch);
        next += n; cap.ReleaseBuffer(n); cap.GetNextPacketSize(out size); } }
    c.Stop(); if (first < 0) throw new Exception("nothing was played");
    byte[] b = new byte[Math.Min(next * ch, all.Length) * 4]; Buffer.BlockCopy(all, 0, b, 0, b.Length); File.WriteAllBytes(path, b);
    string j = String.Format(System.Globalization.CultureInfo.InvariantCulture, "{{\"rate\": {0}, \"channels\": {1}, \"start_ms\": {2:F3}, \"gaps\": {3}}}", rate, ch, first + shift, gaps); File.WriteAllText(path + ".json", j); return j; } }
'@
[Loopback]::Record($Out, $Seconds)
