using System;
using System.Collections.Concurrent;
using System.IO;
using System.Net.Sockets;
using System.Text;
using System.Threading;

namespace TatweerXR.LiveOps
{
    // Control channel to the gateway: newline-delimited JSON over loopback TCP. Reconnects on its own.
    public sealed class GatewayLink : IDisposable
    {
        readonly string host;
        readonly int port;
        readonly ConcurrentQueue<string> inbox = new ConcurrentQueue<string>();
        readonly BlockingCollection<byte[]> outbox = new BlockingCollection<byte[]>(new ConcurrentQueue<byte[]>(), 512);
        readonly Thread worker;
        volatile bool running = true, connected;
        int connectedEvents;
        TcpClient client;

        public bool Connected => connected;

        public GatewayLink(string host, int port)
        {
            this.host = host; this.port = port;
            worker = new Thread(Run) { IsBackground = true, Name = "LiveOps control link" };
            worker.Start();
        }

        // True once after every successful (re)connection.
        public bool ConsumeConnected() => Interlocked.Exchange(ref connectedEvents, 0) > 0;

        public bool TryReceive(out string line) => inbox.TryDequeue(out line);

        public void Send(string json)
        {
            if (!connected) return;
            outbox.TryAdd(Encoding.UTF8.GetBytes(json + "\n"));
        }

        void Run()
        {
            while (running)
            {
                try
                {
                    using (client = new TcpClient { NoDelay = true })
                    {
                        client.Connect(host, port);
                        var stream = client.GetStream();
                        while (outbox.TryTake(out _)) { }
                        connected = true;
                        Interlocked.Exchange(ref connectedEvents, 1);
                        var reader = new Thread(() => Read(stream)) { IsBackground = true, Name = "LiveOps control reader" };
                        reader.Start();
                        while (running && connected)
                        {
                            if (outbox.TryTake(out var data, 200)) stream.Write(data, 0, data.Length);
                        }
                    }
                }
                catch (Exception) { }
                connected = false;
                if (running) Thread.Sleep(400);   // a restarted gateway is found again within half a second
            }
        }

        void Read(NetworkStream stream)
        {
            try
            {
                using (var reader = new StreamReader(stream, new UTF8Encoding(false), false, 8192, true))
                {
                    string line;
                    while (running && (line = reader.ReadLine()) != null)
                        if (line.Length > 1) inbox.Enqueue(line);
                }
            }
            catch (Exception) { }
            connected = false;
        }

        public void Dispose()
        {
            running = false; connected = false;
            try { client?.Close(); } catch (Exception) { }
        }
    }

    // Raw frames to the encoder the gateway started. A slow encoder drops frames here instead of stalling rendering.
    public sealed class FramePump : IDisposable
    {
        struct Frame { public byte[] data; public long number; public double captured; public float pan, tilt, fov, heading, x, z, fa, fe; }

        readonly GatewayLink link;
        readonly int frameBytes;
        readonly BlockingCollection<Frame> queue = new BlockingCollection<Frame>(new ConcurrentQueue<Frame>(), 3);
        readonly ConcurrentBag<byte[]> pool = new ConcurrentBag<byte[]>();
        readonly Thread worker;
        volatile bool running = true, failed, open;
        TcpClient client;

        // Each connection to an encoder has its own id (counting up) and numbers its frames from 0 in the order they enter
        // the encoder; every mark carries both ("c", "i"), so the gateway pairs an encoded frame with exactly its mark.
        static int connections;
        public readonly int Id = System.Threading.Interlocked.Increment(ref connections);

        public bool Failed => failed;
        public bool Open => open;
        public long Sent { get; private set; }
        public long Dropped { get; private set; }

        public FramePump(GatewayLink link, string host, int port, int frameBytes)
        {
            this.link = link; this.frameBytes = frameBytes;
            worker = new Thread(() => Run(host, port)) { IsBackground = true, Name = "LiveOps frame pump" };
            worker.Start();
        }

        public byte[] Rent()
        {
            return pool.TryTake(out var buffer) ? buffer : new byte[frameBytes];
        }

        // Each frame travels with the ptz pose and the body pose it was taken at, so the control room can place it exactly.
        // fa, fe: centre of the VR focus window this frame was rendered with (NaN when the stream has none).
        public void Offer(byte[] data, long number, double captured, float pan, float tilt, float fov, float heading, float x, float z, float fa = float.NaN, float fe = float.NaN)
        {
            if (!open || failed || !queue.TryAdd(new Frame { data = data, number = number, captured = captured, pan = pan, tilt = tilt, fov = fov, heading = heading, x = x, z = z, fa = fa, fe = fe }))
            {
                Dropped++;
                pool.Add(data);
            }
        }

        void Run(string host, int port)
        {
            try
            {
                using (client = new TcpClient { NoDelay = true, SendBufferSize = 4 << 20 })
                {
                    for (int attempt = 0; ; attempt++)
                    {
                        try { client.Connect(host, port); break; }
                        catch (SocketException) { if (attempt >= 20 || !running) throw; Thread.Sleep(150); }
                    }
                    var stream = client.GetStream();
                    open = true;
                    var culture = System.Globalization.CultureInfo.InvariantCulture;
                    while (running)
                    {
                        if (!queue.TryTake(out var frame, 200)) continue;
                        // The mark goes first so the gateway can pair the encoded frame with its capture time.
                        link.Send("{\"t\":\"f\",\"n\":" + frame.number.ToString(culture) + ",\"c\":" + Id.ToString(culture) + ",\"i\":" + Sent.ToString(culture)
                            + ",\"ts\":" + frame.captured.ToString("F1", culture)
                            + ",\"p\":" + frame.pan.ToString("F2", culture) + ",\"q\":" + frame.tilt.ToString("F2", culture) + ",\"v\":" + frame.fov.ToString("F2", culture)
                            + ",\"h\":" + frame.heading.ToString("F2", culture) + ",\"x\":" + frame.x.ToString("F3", culture) + ",\"z\":" + frame.z.ToString("F3", culture)
                            + (float.IsNaN(frame.fa) ? "" : ",\"fa\":" + frame.fa.ToString("F2", culture) + ",\"fe\":" + frame.fe.ToString("F2", culture)) + "}");
                        stream.Write(frame.data, 0, frameBytes);
                        Sent++;
                        pool.Add(frame.data);
                    }
                }
            }
            catch (Exception) { }
            open = false;
            if (running) failed = true;
        }

        public void Dispose()
        {
            running = false; open = false;
            try { client?.Close(); } catch (Exception) { }
        }
    }
}
