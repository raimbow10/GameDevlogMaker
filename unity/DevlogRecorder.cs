// 필수 주석: 꺼낸 옛 버전(work 폴더의 복사본)에만 넣는 촬영 도구입니다. 원본 게임 프로젝트에는 넣지 않습니다.
// 게임 클래스를 전혀 쓰지 않아 어느 시점의 코드와도 함께 컴파일됩니다. 게임을 조작하는 순서는 DevlogScenario.cs에 따로 씁니다.
#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;
using Object = UnityEngine.Object;

/// <summary>명령줄에서 불려 씬을 열고 플레이를 시작합니다.</summary>
public static class DevlogBoot
{
    const string Key = "Devlog.Active";

    public static string Arg(string name, string fallback)
    {
        string[] a = Environment.GetCommandLineArgs();
        int i = Array.IndexOf(a, name);
        return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
    }

    public static void Run()
    {
        ClearSave();
        string scene = Arg("-devlogScene", "");
        if (scene == "") scene = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).FirstOrDefault();
        Debug.Log("[DEVLOG] 씬 열기: " + scene);
        EditorSceneManager.OpenScene(scene, OpenSceneMode.Single);
        // 필수 주석: 플레이를 시작하면 정적 변수가 모두 초기화되므로, 촬영 중이라는 표시는 SessionState에 남깁니다.
        SessionState.SetBool(Key, true);
        EditorApplication.EnterPlaymode();
    }

    // 필수 주석: 지난 촬영의 세이브가 남아 있으면 튜토리얼이 건너뛰어지는 등 같은 시나리오도 결과가 달라집니다. 그래서 늘 처음 상태에서 시작합니다.
    // devlog.py가 회사 이름을 바꿔 둔 복사본이 아니면 실제 게임의 세이브를 지우게 되므로, 그때는 실행하지 않습니다.
    static void ClearSave()
    {
        var save = new DirectoryInfo(Application.persistentDataPath);
        if (PlayerSettings.companyName != "DevlogMaker" || save.Parent.Name != "DevlogMaker")
            throw new InvalidOperationException("세이브가 실제 게임과 분리되지 않아 실행하지 않습니다.");
        PlayerPrefs.DeleteAll();
        if (!save.Exists) return;
        FileInfo[] files = save.GetFiles();
        foreach (FileInfo f in files) f.Delete();
        foreach (DirectoryInfo d in save.GetDirectories()) d.Delete(true);
        if (files.Length > 0) Debug.Log("[DEVLOG] 지난 촬영의 세이브를 비우고 처음 상태에서 시작함");
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void OnPlay()
    {
        if (!SessionState.GetBool(Key, false)) return;
        var go = new GameObject("DevlogRecorder");
        Object.DontDestroyOnLoad(go);
        go.AddComponent<DevlogRecorder>();
    }

    public static void Quit(int code)
    {
        SessionState.SetBool(Key, false);
        EditorApplication.Exit(code);
    }
}

[DefaultExecutionOrder(32000)]
public class DevlogRecorder : MonoBehaviour
{
    // ======================== 시나리오에서 쓰는 값과 함수 ========================
    // 화면 좌표는 모두 픽셀이고 왼쪽 아래가 (0,0)입니다.

    public static int Width { get; private set; }
    public static int Height { get; private set; }
    public static int Fps { get; private set; }

    /// <summary>게임의 메인 카메라.</summary>
    public static Camera Cam { get { return Camera.main != null ? Camera.main : Camera.allCameras.FirstOrDefault(); } }

    public static void Log(string s) { Debug.Log("[DEVLOG] " + s); }

    /// <summary>영상 녹화를 시작합니다. 파일 이름은 name.mp4입니다.</summary>
    public static void StartClip(string name) { I.BeginClip(name); }
    public static void StopClip() { I.EndClip(); }

    /// <summary>지금 화면을 name.png로 저장합니다.</summary>
    public static void Photo(string name)
    {
        I.Grab();
        File.WriteAllBytes(Path.Combine(I._out, name + ".png"), ImageConversion.EncodeToPNG(I._tex));
        I._photos.Add(name);
        Log("사진 " + name);
    }

    /// <summary>영상 시간으로 기다립니다. 게임 배속과 상관없습니다.</summary>
    public static IEnumerator Wait(float seconds)
    {
        int n = Mathf.Max(1, Mathf.RoundToInt(seconds * Fps));
        for (int i = 0; i < n; i++) yield return null;
    }

    /// <summary>조건이 맞을 때까지 기다립니다. 시간이 지나면 이유를 남기고 촬영을 멈춥니다.</summary>
    public static IEnumerator Until(Func<bool> condition, float timeout, string what)
    {
        for (int n = Mathf.RoundToInt(timeout * Fps); n > 0; n--)
        {
            if (condition()) yield break;
            yield return null;
        }
        throw new TimeoutException(timeout + "초 안에 되지 않음: " + what);
    }

    /// <summary>게임 세계 위치를 화면 좌표로 바꿉니다.</summary>
    public static Vector2 ScreenOf(Vector3 world) { return Cam.WorldToScreenPoint(world); }

    /// <summary>UI 가운데의 화면 좌표.</summary>
    public static Vector2 ScreenOfUI(Component ui)
    {
        var corners = new Vector3[4];
        ((RectTransform)ui.transform).GetWorldCorners(corners);
        Camera cam = ui.GetComponentInParent<Canvas>(true).rootCanvas.worldCamera;
        return RectTransformUtility.WorldToScreenPoint(cam != null ? cam : Cam, (corners[0] + corners[2]) * 0.5f);
    }

    /// <summary>촬영에 방해되는 오브젝트를 끕니다.</summary>
    public static void Hide(string objectName)
    {
        var go = GameObject.Find(objectName);
        if (go != null) go.SetActive(false);
        Log((go != null ? "숨김: " : "숨길 대상 없음: ") + objectName);
    }

    /// <summary>지금 씬을 처음부터 다시 시작합니다.</summary>
    public static IEnumerator Restart()
    {
        EditorSceneManager.LoadSceneInPlayMode(SceneManager.GetActiveScene().path, new LoadSceneParameters(LoadSceneMode.Single));
        yield return Wait(0.5f);
    }

    // ---------------- 마우스 ----------------
    // 필수 주석: 창 없이 실행하면 실제 마우스가 없습니다. 가상 마우스를 연결해 게임 코드(Mouse.current)와 UI가 진짜 마우스로 알게 하고,
    // 보는 사람을 위해 커서 그림을 같은 자리에 그립니다.

    public static Vector2 Cursor { get; private set; }

    public static void ShowCursor(Vector2 pos) { I._arrow.gameObject.SetActive(true); I.SendMouse(pos); }

    /// <summary>커서 그림을 숨기고 마우스를 화면 밖으로 보냅니다.</summary>
    public static void HideCursor() { I._arrow.gameObject.SetActive(false); I.SendMouse(new Vector2(-100f, -100f)); }

    public static IEnumerator MoveCursor(Vector2 target, float seconds)
    {
        Vector2 a = Cursor, d = target - a, side = new Vector2(-d.y, d.x) * 0.06f;
        int n = Mathf.Max(1, Mathf.RoundToInt(seconds * Fps));
        for (int i = 1; i <= n; i++)
        {
            float t = Mathf.SmoothStep(0f, 1f, (float)i / n);
            I.SendMouse(a + d * t + side * Mathf.Sin(t * Mathf.PI));
            yield return null;
        }
    }

    /// <summary>마우스 버튼을 누르거나(true) 뗍니다(false).</summary>
    public static IEnumerator Press(bool down, bool right = false)
    {
        I._held = down ? (right ? MouseButton.Right : MouseButton.Left) : (MouseButton?)null;
        for (int i = 1; i <= 3; i++)
        {
            I._arrow.localScale = Vector3.one * (1f - 0.18f * (down ? i / 3f : 1f - i / 3f));
            I.SendMouse(Cursor);
            yield return null;
        }
    }

    public static IEnumerator Click(bool right = false)
    {
        yield return Press(true, right);
        yield return Press(false, right);
    }

    /// <summary>from에서 to까지 끌어다 놓습니다.</summary>
    public static IEnumerator Drag(Vector2 from, Vector2 to, float seconds)
    {
        yield return MoveCursor(from, 0.5f);
        yield return Press(true);
        yield return MoveCursor(to, seconds);
        yield return Wait(0.2f);
        yield return Press(false);
    }

    // ======================== 내부 ========================

    static DevlogRecorder I;

    class Clip { public string name; public int frames; }

    string _out, _ffmpeg;
    RenderTexture _game;   // 게임 카메라가 그리는 화면
    RenderTexture _rt;     // 게임 화면 위에 UI까지 얹은 최종 화면
    Texture2D _tex;
    byte[] _buffer;
    readonly List<Clip> _clips = new List<Clip>();
    readonly List<string> _photos = new List<string>();
    readonly List<string> _errors = new List<string>();
    int _errorCount;

    Clip _clip;
    System.Diagnostics.Process _proc;
    Stream _pipe;

    readonly System.Diagnostics.Stopwatch _clock = System.Diagnostics.Stopwatch.StartNew();
    double _last;

    void Awake()
    {
        I = this;
        _out = DevlogBoot.Arg("-devlogOut", "DevlogOut");
        _ffmpeg = DevlogBoot.Arg("-devlogFfmpeg", "ffmpeg");
        string[] size = DevlogBoot.Arg("-devlogSize", "1920x1080").Split('x');
        Width = int.Parse(size[0]);
        Height = int.Parse(size[1]);
        Fps = int.Parse(DevlogBoot.Arg("-devlogFps", "30"));
        Directory.CreateDirectory(_out);

        Application.runInBackground = true;
        Time.captureFramerate = Fps;
        Application.logMessageReceived += OnLog;

        SetupScreen();
        SetupMouse();
        AdoptCanvases();
        SceneManager.sceneLoaded += (scene, mode) => { AdoptCanvases(); AimCameras(); };
    }

    IEnumerator Start()
    {
        yield return null;
        Type t = typeof(DevlogRecorder).Assembly.GetType("DevlogScenario");
        var play = t != null ? t.GetMethod("Play") : null;
        IEnumerator root = play != null ? (IEnumerator)play.Invoke(null, null) : Probe();

        // 필수 주석: 중첩 코루틴 안에서 예외가 나면 유니티는 조용히 멈춰 버립니다. 직접 한 단계씩 돌려 예외를 잡고 바로 끝냅니다.
        var stack = new Stack<IEnumerator>();
        stack.Push(root);
        while (stack.Count > 0)
        {
            object current;
            try
            {
                if (!stack.Peek().MoveNext()) { stack.Pop(); continue; }
                current = stack.Peek().Current;
            }
            catch (Exception e)
            {
                Finish(e.GetType().Name + ": " + e.Message + "\n" + e.StackTrace);
                yield break;
            }
            if (current is IEnumerator nested) stack.Push(nested);
            else yield return current;
        }
        Finish("");
    }

    void LateUpdate()
    {
        AdoptCanvases();
        AimCameras();
        // 필수 주석: 게임이 통째로 멈추면 유니티 안에서는 알 수 없습니다. 살아 있다는 표시를 파일로 남기고 devlog.py가 그 시각을 봅니다.
        if (Time.frameCount % Fps == 0) File.WriteAllText(Path.Combine(_out, "alive"), "");

        // 필수 주석: 배속과 무관한 연출(DOTween unscaled 등)은 실제 시간을 씁니다. 한 프레임을 실제로도 1/Fps초로 맞춰야 영상과 속도가 같아집니다.
        double wait = 1000.0 / Fps - (_clock.Elapsed.TotalMilliseconds - _last);
        if (wait > 1) System.Threading.Thread.Sleep((int)wait);
        _last = _clock.Elapsed.TotalMilliseconds;

        if (_clip == null) return;
        Grab();
        _tex.GetRawTextureData<byte>().CopyTo(_buffer);
        _pipe.Write(_buffer, 0, _buffer.Length);
        _clip.frames++;
    }

    void OnLog(string message, string stack, LogType type)
    {
        if (type != LogType.Error && type != LogType.Exception) return;
        // 필수 주석: 유니티 편집기나 편집기용 플러그인이 스스로 돌리는 작업의 오류는 게임과 무관하므로 세지 않습니다.
        if (stack.Contains("EditorApplication.Internal_Call") || stack.Contains("EditorApplication:Internal_Call")) return;
        _errorCount++;
        string line = message.Split('\n')[0];
        if (_errors.Count < 5 && !_errors.Contains(line)) _errors.Add(line);
    }

    // ---------------- 화면 그리기 ----------------
    // 필수 주석: 화면에 바로 그리는 UI(Overlay)는 카메라로 찍히지 않습니다. 게다가 게임 코드는 Overlay UI의 위치가 화면 픽셀과 같다고 보고
    // 좌표를 넣습니다. 그래서 Overlay UI를 "1픽셀 = 1유닛"인 평면으로 옮겨 같은 좌표가 그대로 통하게 하고,
    // 그 평면만 보는 카메라로 게임 화면 위에 겹쳐 그립니다.

    Camera _ui;
    int _uiLayer;
    readonly List<Canvas> _adopted = new List<Canvas>();

    void SetupScreen()
    {
        _game = new RenderTexture(Width, Height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { filterMode = FilterMode.Point };
        _rt = new RenderTexture(Width, Height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        _tex = new Texture2D(Width, Height, TextureFormat.RGBA32, false);
        _buffer = new byte[Width * Height * 4];

        // 31번은 유니티 편집기가 미리보기에 쓰므로 30번부터 빈 층을 찾습니다.
        _uiLayer = Enumerable.Range(8, 23).Reverse().Where(i => LayerMask.LayerToName(i) == "").DefaultIfEmpty(31).First();
        _ui = new GameObject("DevlogUICamera").AddComponent<Camera>();
        _ui.transform.SetParent(transform, false);
        _ui.transform.position = new Vector3(Width / 2f, Height / 2f, -1000f);
        _ui.orthographic = true;
        _ui.orthographicSize = Height / 2f;
        _ui.nearClipPlane = 1f;
        _ui.farClipPlane = 2000f;
        _ui.clearFlags = CameraClearFlags.SolidColor;
        _ui.backgroundColor = Color.black;
        _ui.cullingMask = 1 << _uiLayer;
        _ui.depth = 100f;
        _ui.targetTexture = _rt;
        _ui.enabled = false; // 직접 그릴 때만 씁니다.

        var back = new GameObject("game").AddComponent<RawImage>();
        back.transform.SetParent(MakePlane("DevlogGameView", -32768), false);
        back.rectTransform.sizeDelta = new Vector2(Width, Height);
        back.texture = _game;
        // 필수 주석: 게임 화면의 알파 값은 1이 아닐 수 있습니다. 불투명 셰이더로 그려야 어두워지지 않습니다.
        back.material = new Material(Shader.Find("Unlit/Texture"));
        AimCameras();
    }

    RectTransform MakePlane(string planeName, int order)
    {
        var canvas = new GameObject(planeName) { layer = _uiLayer }.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.WorldSpace;
        canvas.worldCamera = _ui;
        canvas.sortingOrder = order;
        var rt = (RectTransform)canvas.transform;
        rt.SetParent(transform, false);
        rt.sizeDelta = new Vector2(Width, Height);
        rt.position = new Vector3(Width / 2f, Height / 2f, 0f);
        return rt;
    }

    void AdoptCanvases()
    {
        foreach (Canvas c in Object.FindObjectsByType<Canvas>(FindObjectsInactive.Include, FindObjectsSortMode.None))
        {
            bool overlay = c.renderMode == RenderMode.ScreenSpaceOverlay
                || (c.renderMode == RenderMode.ScreenSpaceCamera && c.worldCamera == null && Time.frameCount > 5);
            if (!overlay || (c.transform.parent != null && c.transform.parent.GetComponentInParent<Canvas>(true) != null)) continue;
            c.renderMode = RenderMode.WorldSpace;
            c.worldCamera = _ui;
            c.sortingLayerID = 0;
            _adopted.Add(c);
        }
        _adopted.RemoveAll(c => c == null);
        foreach (Canvas c in _adopted)
        {
            PlaceOnPlane(c);
            // 카메라가 무엇을 그릴지는 캔버스가 붙은 오브젝트의 층으로 정해집니다. 안에 든 그림들의 층은 건드리지 않습니다.
            foreach (Canvas n in c.GetComponentsInChildren<Canvas>(true)) n.gameObject.layer = _uiLayer;
        }
    }

    void PlaceOnPlane(Canvas c)
    {
        float f = Mathf.Max(0.0001f, ScaleOf(c));
        var rt = (RectTransform)c.transform;
        Vector3 p = rt.parent != null ? rt.parent.lossyScale : Vector3.one;
        var scale = new Vector3(f / (p.x == 0f ? 1f : p.x), f / (p.y == 0f ? 1f : p.y), f / (p.z == 0f ? 1f : p.z));
        var middle = new Vector2(0.5f, 0.5f);
        var size = new Vector2(Width / f, Height / f);
        var position = new Vector3(Width / 2f, Height / 2f, 0f);
        if (rt.anchorMin != middle) rt.anchorMin = middle;
        if (rt.anchorMax != middle) rt.anchorMax = middle;
        if (rt.pivot != middle) rt.pivot = middle;
        if (rt.sizeDelta != size) rt.sizeDelta = size;
        if (rt.localScale != scale) rt.localScale = scale;
        if (rt.rotation != Quaternion.identity) rt.rotation = Quaternion.identity;
        if (rt.position != position) rt.position = position;
    }

    /// <summary>CanvasScaler가 이 화면 크기에서 정했을 배율입니다.</summary>
    static float ScaleOf(Canvas c)
    {
        var s = c.GetComponent<CanvasScaler>();
        if (s == null || !s.enabled) return c.scaleFactor;
        float f = s.scaleFactor;
        if (s.uiScaleMode == CanvasScaler.ScaleMode.ScaleWithScreenSize)
        {
            float x = Width / s.referenceResolution.x, y = Height / s.referenceResolution.y;
            if (s.screenMatchMode == CanvasScaler.ScreenMatchMode.Expand) f = Mathf.Min(x, y);
            else if (s.screenMatchMode == CanvasScaler.ScreenMatchMode.Shrink) f = Mathf.Max(x, y);
            else f = Mathf.Pow(2f, Mathf.Lerp(Mathf.Log(x, 2f), Mathf.Log(y, 2f), s.matchWidthOrHeight));
        }
        // 필수 주석: 월드 캔버스에서는 이 값이 canvas.scaleFactor가 됩니다. 게임 코드가 scaleFactor를 읽어도 원래와 같은 값을 받게 합니다.
        s.dynamicPixelsPerUnit = f;
        return f;
    }

    /// <summary>게임 카메라들이 촬영용 화면에 그리게 하고, 그릴 순서대로 돌려줍니다.</summary>
    List<Camera> AimCameras()
    {
        var list = new List<Camera>();
        foreach (Camera c in Camera.allCameras)
        {
            c.cullingMask &= ~(1 << _uiLayer);
            // URP에서 다른 카메라에 얹힌 카메라는 바탕 카메라가 함께 그립니다.
            Component urp = c.GetComponent("UniversalAdditionalCameraData");
            if (urp != null && Convert.ToInt32(urp.GetType().GetProperty("renderType").GetValue(urp)) == 1) continue;
            if (c.targetTexture == null) c.targetTexture = _game;
            list.Add(c);
        }
        return list.OrderBy(c => c.targetTexture == _game ? 1 : 0).ThenBy(c => c.depth).ToList();
    }

    void Grab()
    {
        AdoptCanvases();
        Canvas.ForceUpdateCanvases();
        foreach (Camera c in AimCameras()) c.Render();
        _ui.Render();
        RenderTexture before = RenderTexture.active;
        RenderTexture.active = _rt;
        _tex.ReadPixels(new Rect(0, 0, Width, Height), 0, 0, false);
        RenderTexture.active = before;
    }

    // ---------------- 영상 저장 ----------------

    void BeginClip(string clipName)
    {
        if (_clip != null) EndClip();
        var psi = new System.Diagnostics.ProcessStartInfo(_ffmpeg,
            "-y -loglevel error -f rawvideo -pix_fmt rgba -s " + Width + "x" + Height + " -r " + Fps +
            " -i - -vf vflip -c:v libx264 -preset veryfast -crf 14 -pix_fmt yuv420p \"" + Path.Combine(_out, clipName + ".mp4") + "\"")
        { UseShellExecute = false, RedirectStandardInput = true, CreateNoWindow = true };
        _proc = System.Diagnostics.Process.Start(psi);
        _pipe = _proc.StandardInput.BaseStream;
        _clip = new Clip { name = clipName };
        _clips.Add(_clip);
        Log("녹화 시작 " + clipName);
    }

    void EndClip()
    {
        if (_clip == null) return;
        _pipe.Flush();
        _pipe.Close();
        _proc.WaitForExit(30000);
        Log("녹화 끝 " + _clip.name + " " + (_clip.frames / (float)Fps).ToString("F1") + "초");
        _clip = null;
    }

    void Finish(string error)
    {
        EndClip();
        var sb = new StringBuilder("{\"clips\":[");
        sb.Append(string.Join(",", _clips.Select(c => "{\"name\":" + Q(c.name) + ",\"frames\":" + c.frames + "}")));
        sb.Append("],\"photos\":[").Append(string.Join(",", _photos.Select(Q)));
        sb.Append("],\"gameErrors\":").Append(_errorCount);
        sb.Append(",\"errorSamples\":[").Append(string.Join(",", _errors.Select(Q)));
        sb.Append("],\"error\":").Append(Q(error)).Append("}");
        File.WriteAllText(Path.Combine(_out, "result.json"), sb.ToString(), new UTF8Encoding(false));
        Log(error == "" ? "촬영 끝" : "촬영 중단: " + error);
        DevlogBoot.Quit(error == "" ? 0 : 1);
    }

    static string Q(string s)
    {
        return "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "").Replace("\n", "\\n").Replace("\t", " ") + "\"";
    }

    // ---------------- 탐색 촬영 (시나리오가 없을 때) ----------------

    IEnumerator Probe()
    {
        Photo("probe_start");
        yield return Wait(6f);
        Photo("probe_6s");
        Log("카메라: " + string.Join(", ", Camera.allCameras.Select(c => c.name + "(크기 " + c.orthographicSize + ")")));
        foreach (GameObject root in SceneManager.GetActiveScene().GetRootGameObjects())
        {
            var types = root.GetComponentsInChildren<MonoBehaviour>(true)
                .Where(m => m != null && m.GetType().Assembly.GetName().Name.StartsWith("Assembly-CSharp"))
                .GroupBy(m => m.GetType().Name).Select(g => g.Key + (g.Count() > 1 ? "x" + g.Count() : ""));
            Log("오브젝트 " + root.name + (root.activeSelf ? "" : " (꺼짐)") + ": " + string.Join(", ", types));
        }
    }

    // ---------------- 가상 마우스와 커서 그림 ----------------

    Mouse _mouse;
    MouseButton? _held;
    RectTransform _arrow;

    static readonly string[] Arrow =
    {
        "X...........", "XX..........", "XoX.........", "XooX........", "XoooX.......", "XooooX......", "XoooooX.....",
        "XooooooX....", "XoooooooX...", "XooooooooX..", "XoooooooooX.", "XooooooXXXXX", "XoooXooX....", "XooXXooX....",
        "XoX..XooX...", "XX...XooX...", "X.....XooX..", "......XooX..", ".......XX...",
    };

    void SetupMouse()
    {
        // 필수 주석: 창이 없거나 뒤에 있어도 게임이 마우스 입력을 받게 하고, 사용자의 실제 마우스는 게임에 닿지 않게 끕니다.
        InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
        InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
        foreach (InputDevice d in InputSystem.devices.Where(d => d is Pointer).ToArray()) InputSystem.DisableDevice(d);
        _mouse = InputSystem.AddDevice<Mouse>("DevlogMouse");

        int w = Arrow[0].Length, h = Arrow.Length;
        var tex = new Texture2D(w, h, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point };
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                char ch = Arrow[y][x];
                tex.SetPixel(x, h - 1 - y, ch == 'X' ? Color.black : ch == 'o' ? Color.white : Color.clear);
            }
        tex.Apply();
        var image = new GameObject("arrow").AddComponent<RawImage>();
        image.texture = tex;
        _arrow = image.rectTransform;
        _arrow.SetParent(MakePlane("DevlogCursor", 32767), false);
        _arrow.pivot = new Vector2(0f, 1f);
        _arrow.sizeDelta = new Vector2(w, h) * Mathf.Max(1, Mathf.RoundToInt(Height / 360f));
        HideCursor();
    }

    void SendMouse(Vector2 p)
    {
        var state = new MouseState { position = p, delta = p - Cursor };
        if (_held.HasValue) state = state.WithButton(_held.Value);
        InputSystem.QueueStateEvent(_mouse, state);
        Cursor = p;
        _arrow.position = p;
    }
}
#endif
