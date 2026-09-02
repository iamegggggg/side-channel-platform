// HardwareAgent
//
// 用 LibreHardwareMonitorLib 讀取真實硬體感測器（CPU/GPU/記憶體/網路），
// 開一個很簡單的本地 HTTP 服務，讓 Python 那邊的 recorder.py 可以直接打
// http://localhost:8585/sample 拿到跟訓練資料同一套欄位、同一個資料來源
// （LibreHardwareMonitor 系列工具）取得的數值，取代原本 psutil 的近似值。
//
// 使用方式：
//   dotnet run                 → 監聽 http://localhost:8585/
//   dotnet run -- 9000         → 監聽 http://localhost:9000/
//
// Windows 上請用系統管理員身分執行（terminal 用「以系統管理員身分執行」開啟），
// 否則大部分感測器（尤其是 CPU Package 功耗）讀不到，會回傳 0。

using System.Net;
using System.Text;
using System.Text.Json;
using LibreHardwareMonitor.Hardware;

namespace HardwareAgent;

public class UpdateVisitor : IVisitor
{
    public void VisitComputer(IComputer computer) => computer.Traverse(this);

    public void VisitHardware(IHardware hardware)
    {
        hardware.Update();
        foreach (IHardware subHardware in hardware.SubHardware)
            subHardware.Accept(this);
    }

    public void VisitSensor(ISensor sensor) { }
    public void VisitParameter(IParameter parameter) { }
}

internal static class Program
{
    // 對應 Python 端 models/website/pipeline.py 的 FEATURES 欄位名稱，
    // 剛好都是 LibreHardwareMonitor 預設的感測器名稱。
    private static readonly string[] RequiredFields =
    {
        "CPU Total", "CPU Package", "Memory Used", "Memory",
        "GPU Core", "GPU Power", "Upload Speed", "Download Speed",
    };

    private static Computer? _computer;
    private static readonly object SensorLock = new();

    private static void Main(string[] args)
    {
        int port = 8585;
        if (args.Length > 0 && int.TryParse(args[0], out int parsedPort))
            port = parsedPort;

        _computer = new Computer
        {
            IsCpuEnabled = true,
            IsGpuEnabled = true,
            IsMemoryEnabled = true,
            IsMotherboardEnabled = true,
            IsControllerEnabled = true,
            IsNetworkEnabled = true,
            IsStorageEnabled = true,
            IsPowerMonitorEnabled = true,
        };
        _computer.Open();
        _computer.Accept(new UpdateVisitor());

        var listener = new HttpListener();
        listener.Prefixes.Add($"http://localhost:{port}/");
        listener.Start();

        Console.WriteLine($"[HardwareAgent] 監聽中：http://localhost:{port}/sample");
        Console.WriteLine("[HardwareAgent] 如果大部分數值是 0，請確認是用系統管理員身分執行的。Ctrl+C 結束。");

        var cts = new CancellationTokenSource();
        Console.CancelKeyPress += (_, e) =>
        {
            e.Cancel = true;
            cts.Cancel();
            listener.Stop();
        };

        while (!cts.IsCancellationRequested)
        {
            HttpListenerContext ctx;
            try
            {
                ctx = listener.GetContext();
            }
            catch (HttpListenerException)
            {
                break; // listener.Stop() 被呼叫時會丟這個例外，正常結束流程
            }

            ThreadPool.QueueUserWorkItem(_ => HandleRequest(ctx));
        }

        _computer.Close();
    }

    private static void HandleRequest(HttpListenerContext ctx)
    {
        try
        {
            string path = ctx.Request.Url?.AbsolutePath ?? "/";
            switch (path)
            {
                case "/sample":
                    WriteJson(ctx, 200, ReadSample());
                    break;
                case "/health":
                    WriteJson(ctx, 200, new Dictionary<string, object> { ["status"] = "ok" });
                    break;
                default:
                    ctx.Response.StatusCode = 404;
                    ctx.Response.Close();
                    break;
            }
        }
        catch (Exception e)
        {
            try
            {
                WriteJson(ctx, 500, new Dictionary<string, object> { ["error"] = e.Message });
            }
            catch
            {
                // 連錯誤回應都寫不出去就放棄，避免整個 agent 掛掉
            }
        }
    }

    private static Dictionary<string, object> ReadSample()
    {
        var sensors = new Dictionary<string, double>();

        lock (SensorLock)
        {
            _computer!.Accept(new UpdateVisitor());
            foreach (IHardware hardware in _computer.Hardware)
            {
                CollectSensors(hardware, sensors);
                foreach (IHardware sub in hardware.SubHardware)
                    CollectSensors(sub, sensors);
            }
        }

        var result = new Dictionary<string, object>
        {
            ["Time"] = DateTime.Now.ToString("MM/dd/yyyy HH:mm:ss"),
        };
        foreach (string field in RequiredFields)
            result[field] = sensors.TryGetValue(field, out double v) ? v : 0.0;

        return result;
    }

    private static void CollectSensors(IHardware hardware, Dictionary<string, double> sensors)
    {
        foreach (ISensor sensor in hardware.Sensors)
        {
            if (!sensor.Value.HasValue)
                continue;

            // 網路上/下傳速度可能有好幾張網卡（有線/無線/虛擬），加總比較合理；
            // 其他欄位（CPU/GPU/記憶體）正常只會有一組，取第一個找到的就好。
            if (sensor.Name is "Upload Speed" or "Download Speed")
                sensors[sensor.Name] = sensors.GetValueOrDefault(sensor.Name) + sensor.Value.Value;
            else if (!sensors.ContainsKey(sensor.Name))
                sensors[sensor.Name] = sensor.Value.Value;
        }
    }

    private static void WriteJson(HttpListenerContext ctx, int statusCode, object payload)
    {
        string json = JsonSerializer.Serialize(payload);
        byte[] buffer = Encoding.UTF8.GetBytes(json);
        ctx.Response.StatusCode = statusCode;
        ctx.Response.ContentType = "application/json; charset=utf-8";
        ctx.Response.ContentLength64 = buffer.Length;
        ctx.Response.OutputStream.Write(buffer, 0, buffer.Length);
        ctx.Response.OutputStream.Close();
    }
}
