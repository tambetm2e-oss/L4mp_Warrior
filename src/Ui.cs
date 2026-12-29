using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

namespace L4mpInstaller {

public static class Theme {
    public static readonly Color Bg = Color.FromArgb(10, 22, 33);
    public static readonly Color Panel = Color.FromArgb(14, 32, 46);
    public static readonly Color Border = Color.FromArgb(28, 54, 72);
    public static readonly Color Text = Color.FromArgb(214, 224, 232);
    public static readonly Color Muted = Color.FromArgb(138, 160, 176);
    public static readonly Color Green = Color.FromArgb(139, 198, 63);
    public static readonly Color GreenD = Color.FromArgb(18, 30, 8);
    public static readonly Color Btn = Color.FromArgb(18, 42, 60);
    public static readonly Color BtnHot = Color.FromArgb(28, 64, 90);
    public static readonly Color Sel = Color.FromArgb(22, 52, 72);

    public static Font F(float pt, bool bold) {
        float s = pt < 9f ? pt + 2f : (pt < 9.5f ? pt + 1f : pt);
        return new Font("Segoe UI", s, bold ? FontStyle.Bold : FontStyle.Regular);
    }

    public static Button MakeButton(string text, int x, int y, int w, int h, bool primary) {
        var b = new Button();
        b.Text = text;
        b.SetBounds(x, y, w, h);
        b.FlatStyle = FlatStyle.Flat;
        b.UseVisualStyleBackColor = false;
        b.FlatAppearance.BorderColor = primary ? Green : Border;
        b.FlatAppearance.MouseOverBackColor = primary ? Color.FromArgb(160, 215, 80) : BtnHot;
        b.BackColor = primary ? Green : Btn;
        b.ForeColor = primary ? GreenD : Text;
        b.Font = F(9f, primary);
        b.Cursor = Cursors.Hand;
        return b;
    }

    public static Label MakeLabel(string text, int x, int y, int w, int h, bool muted, float pt) {
        var l = new Label();
        l.Text = text;
        l.SetBounds(x, y, w, h);
        l.ForeColor = muted ? Muted : Text;
        l.BackColor = Color.Transparent;
        l.Font = F(pt, false);
        return l;
    }

    public static void StyleForm(Form f) {
        f.BackColor = Bg;
        f.ForeColor = Text;
        f.Font = F(9f, false);
        f.FormBorderStyle = FormBorderStyle.FixedDialog;
        f.MaximizeBox = false;
        f.MinimizeBox = false;
        f.ShowInTaskbar = false;
        f.StartPosition = FormStartPosition.CenterParent;
    }
}

public static class Assets {
    // UI pictures are kept as files in payload\ui\ (not inside the exe).
    public static Image Load(string name) {
        try {
            byte[] b = Payload.TryGet("ui/" + name);
            if (b == null) return null;
            using (var ms = new MemoryStream(b)) {
                using (var im = Image.FromStream(ms)) {
                    return new Bitmap(im);
                }
            }
        } catch (Exception) { return null; }
    }
}

// ---- simple dialogs ----
public class TextForm : Form {
    public TextForm(string title, string body) {
        Theme.StyleForm(this);
        Text = title;
        int cw = 520, pad = 18;
        Size m = TextRenderer.MeasureText(body, Theme.F(9f, false), new Size(cw - 2 * pad - 24, 0), TextFormatFlags.WordBreak);
        int th = Math.Min(Math.Max(m.Height + 16, 60), 480);
        ClientSize = new Size(cw, pad + th + pad + 32 + pad);
        var tb = new TextBox();
        tb.Multiline = true;
        tb.ReadOnly = true;
        tb.ScrollBars = ScrollBars.Vertical;
        tb.BorderStyle = BorderStyle.None;
        tb.BackColor = Theme.Panel;
        tb.ForeColor = Theme.Text;
        tb.Font = Theme.F(9f, false);
        tb.Text = body.Replace("\r\n", "\n").Replace("\n", "\r\n");
        tb.SetBounds(pad, pad, cw - 2 * pad, th);
        Controls.Add(tb);
        var close = Theme.MakeButton(Data.T("close"), cw - pad - 100, pad + th + pad, 100, 32, false);
        close.DialogResult = DialogResult.OK;
        Controls.Add(close);
        AcceptButton = close;
        CancelButton = close;
        tb.Select(0, 0);
    }
}

public class ImageForm : Form {
    public ImageForm(Mod m) {
        Theme.StyleForm(this);
        Text = Data.ModName(m);
        Image im = Assets.Load(Path.GetFileName(m.Preview));
        int cw = 560, pad = 16;
        string desc = Data.ModShort(m);
        Size dm = TextRenderer.MeasureText(desc, Theme.F(9f, false), new Size(cw - 2 * pad, 0), TextFormatFlags.WordBreak);
        int iw = cw - 2 * pad, ih = 0;
        if (im != null) {
            ih = iw * im.Height / im.Width;
            if (im.Width < iw / 2) { iw = im.Width; ih = im.Height; }   // small tall previews keep their size
            if (ih > 420) { iw = iw * 420 / ih; ih = 420; }
        }
        ClientSize = new Size(cw, pad + dm.Height + 10 + ih + pad + 32 + pad);
        Controls.Add(Theme.MakeLabel(desc, pad, pad, cw - 2 * pad, dm.Height + 4, false, 9f));
        if (im != null) {
            var pb = new PictureBox();
            pb.Image = im;
            pb.SizeMode = PictureBoxSizeMode.Zoom;
            pb.SetBounds((cw - iw) / 2, pad + dm.Height + 10, iw, ih);
            pb.BackColor = Theme.Panel;
            Controls.Add(pb);
        }
        var close = Theme.MakeButton(Data.T("close"), cw - pad - 100, ClientSize.Height - pad - 32, 100, 32, false);
        close.DialogResult = DialogResult.OK;
        Controls.Add(close);
        CancelButton = close;
    }
}

public class DistForm : Form {
    public int SizeValue;
    public uint ColorRef;
    NumericUpDown num;
    Label preview;
    Panel swatch;

    static Color FromRef(uint c) { return Color.FromArgb((int)(c & 255), (int)((c >> 8) & 255), (int)((c >> 16) & 255)); }
    static uint ToRef(Color c) { return (uint)(c.R | (c.G << 8) | (c.B << 16)); }

    public DistForm(string title, int size, uint colorRef) {
        Theme.StyleForm(this);
        Text = title;
        SizeValue = size;
        ColorRef = colorRef;
        int cw = 420, pad = 18;
        ClientSize = new Size(cw, 270);

        var pb = new Panel();
        pb.SetBounds(pad, pad, cw - 2 * pad, 84);
        pb.BackColor = Theme.Panel;
        pb.BorderStyle = BorderStyle.FixedSingle;
        Controls.Add(pb);
        preview = new Label();
        preview.Text = "125 m";
        preview.Dock = DockStyle.Fill;
        preview.TextAlign = ContentAlignment.MiddleCenter;
        preview.BackColor = Color.Transparent;
        pb.Controls.Add(preview);

        int y = pad + 100;
        Controls.Add(Theme.MakeLabel(Data.T("textSize"), pad, y + 4, 160, 24, false, 9f));
        num = new NumericUpDown();
        num.Minimum = 8; num.Maximum = 40; num.Value = Math.Max(8, Math.Min(40, size));
        num.SetBounds(cw - pad - 100, y, 100, 28);
        num.BackColor = Theme.Panel; num.ForeColor = Theme.Text;
        num.ValueChanged += delegate { SizeValue = (int)num.Value; UpdatePreview(); };
        Controls.Add(num);

        y += 40;
        Controls.Add(Theme.MakeLabel(Data.T("textCol"), pad, y + 4, 160, 24, false, 9f));
        swatch = new Panel();
        swatch.SetBounds(cw - pad - 130, y + 2, 24, 24);
        swatch.BorderStyle = BorderStyle.FixedSingle;
        Controls.Add(swatch);
        var pick = Theme.MakeButton("...", cw - pad - 100, y, 100, 28, false);
        pick.Click += delegate {
            using (var cd = new ColorDialog()) {
                cd.FullOpen = true;
                cd.Color = FromRef(ColorRef);
                if (cd.ShowDialog(this) == DialogResult.OK) {
                    ColorRef = ToRef(cd.Color);
                    UpdatePreview();
                }
            }
        };
        Controls.Add(pick);

        y += 50;
        Controls.Add(Theme.MakeLabel(Data.T("l4mpMod"), pad, y + 6, 200, 22, true, 8f));
        var apply = Theme.MakeButton(Data.T("apply"), cw - pad - 100, y, 100, 32, true);
        apply.DialogResult = DialogResult.OK;
        Controls.Add(apply);
        AcceptButton = apply;
        UpdatePreview();
    }

    void UpdatePreview() {
        preview.ForeColor = FromRef(ColorRef);
        preview.Font = new Font("Segoe UI", Math.Max(8f, SizeValue * 0.75f), FontStyle.Bold);
        swatch.BackColor = FromRef(ColorRef);
    }
}

public class LangForm : Form {
    List<Button> btns = new List<Button>();
    Button cont;

    public LangForm() {
        Theme.StyleForm(this);
        Text = "L4mp";
        StartPosition = FormStartPosition.CenterScreen;
        int cw = 400, pad = 20;
        ClientSize = new Size(cw, pad + 48 + 5 * 36 + 50 + pad);
        var head = Theme.MakeLabel(Data.T("chooseLang"), pad, pad, cw - 2 * pad, 40, false, 10f);
        head.TextAlign = ContentAlignment.MiddleCenter;
        head.Font = Theme.F(10f, true);
        Controls.Add(head);
        int y = pad + 48;
        for (int i = 0; i < Data.LangNames.Length; i++) {
            int idx = i;
            var b = Theme.MakeButton(Data.LangNames[i], pad, y, cw - 2 * pad, 30, false);
            b.Font = Theme.F(10f, false);
            b.Click += delegate { Data.Lang = idx; Refresh2(); };
            Controls.Add(b);
            btns.Add(b);
            y += 36;
        }
        cont = Theme.MakeButton(Data.T("cont"), cw - pad - 130, y + 8, 130, 32, true);
        cont.DialogResult = DialogResult.OK;
        Controls.Add(cont);
        AcceptButton = cont;
        Refresh2();
    }

    void Refresh2() {
        for (int i = 0; i < btns.Count; i++) {
            bool on = i == Data.Lang;
            btns[i].BackColor = on ? Theme.Green : Theme.Btn;
            btns[i].ForeColor = on ? Theme.GreenD : Theme.Text;
        }
        cont.Text = Data.T("cont");
    }
}

public class InstallForm : Form {
    Plan plan;
    ListBox list;
    Label status;
    Button finish;
    LinkLabel donate;
    Panel donateBox;
    const string DonateUrl = "https://paypal.me/L4mpSupport";
    const string DonateShown = "paypal.me/L4mpSupport";
    bool done;
    string failure;
    public bool Success;

    public InstallForm(Plan p) {
        plan = p;
        Theme.StyleForm(this);
        Text = Data.T("installing");
        int cw = 560, ch = 470, pad = 16;
        ClientSize = new Size(cw, ch);
        status = Theme.MakeLabel(Data.T("installing"), pad, pad, cw - 2 * pad, 26, false, 12f);
        status.Font = Theme.F(12f, true);
        Controls.Add(status);
        list = new ListBox();
        list.SetBounds(pad, pad + 34, cw - 2 * pad, 298);
        list.BackColor = Theme.Panel;
        list.ForeColor = Theme.Muted;
        list.BorderStyle = BorderStyle.FixedSingle;
        list.Font = Theme.F(8.5f, false);
        list.HorizontalScrollbar = true;
        Controls.Add(list);
        // Finish sits on the left; the support box takes the right side of the bottom row.
        int bx = pad + 126, by = pad + 34 + 298 + 8, bw = cw - pad - bx, bh = ch - pad - by;
        donateBox = new Panel();
        donateBox.SetBounds(bx, by, bw, bh);
        donateBox.BackColor = Theme.Panel;
        donateBox.BorderStyle = BorderStyle.FixedSingle;
        donateBox.Visible = false;
        var bar = new Panel();
        bar.SetBounds(0, 0, 5, bh);
        bar.BackColor = Theme.Green;
        donateBox.Controls.Add(bar);
        donate = new LinkLabel();
        donate.SetBounds(16, 8, bw - 16 - 10, bh - 16);
        donate.BackColor = Color.Transparent;
        donate.ForeColor = Theme.Text;
        donate.LinkColor = Theme.Green;
        donate.ActiveLinkColor = Theme.Green;
        donate.VisitedLinkColor = Theme.Green;
        donate.Font = Theme.F(10f, false);
        donate.LinkClicked += delegate {
            try {
                var psi = new System.Diagnostics.ProcessStartInfo(DonateUrl);
                psi.UseShellExecute = true;
                System.Diagnostics.Process.Start(psi);
            } catch (Exception) { }
        };
        donateBox.Controls.Add(donate);
        Controls.Add(donateBox);
        finish = Theme.MakeButton(Data.T("finish"), pad, ch - pad - 36, 110, 34, true);
        finish.Enabled = false;
        finish.DialogResult = DialogResult.OK;
        Controls.Add(finish);
        AcceptButton = null;
        FormClosing += delegate (object s, FormClosingEventArgs e) { if (!done) e.Cancel = true; };
        Shown += delegate { Start(); };
    }

    void AddLine(string s) {
        if (InvokeRequired) { BeginInvoke(new Action<string>(AddLine), s); return; }
        list.Items.Add(s);
        list.TopIndex = Math.Max(0, list.Items.Count - 1);
    }

    void Start() {
        var t = new Thread(delegate () {
            try {
                var inst = new Inst(plan, AddLine);
                inst.Run();
            } catch (Exception e) {
                failure = e.Message;
            }
            BeginInvoke(new Action(Finished));
        });
        t.IsBackground = true;
        t.Start();
    }

    void Finished() {
        done = true;
        Success = failure == null;
        status.Text = Success ? Data.T("doneTitle") : Data.T("failTitle");
        status.ForeColor = Success ? Theme.Green : Color.FromArgb(240, 120, 100);
        if (!Success) list.Items.Add(failure);
        else {
            list.Items.Add(Data.T("doneText"));
            string t = Data.T("donate");
            int i = t.IndexOf("{0}");
            donate.Text = t.Replace("{0}", DonateShown);
            if (i >= 0) donate.Links.Add(i, DonateShown.Length);
            donateBox.Visible = true;
        }
        list.TopIndex = Math.Max(0, list.Items.Count - 1);
        finish.Enabled = true;
        finish.Focus();
    }
}

// ---- main window ----
public class MainForm : Form {
    class Row {
        public Panel P;
        public CheckBox Cb;
        public Button Info;
        public Mod M;
    }

    List<Row> rows = new List<Row>();
    int sel = -1;
    int reticle = 1, zoom = 200, distSize = 14;
    bool hpCb = true;
    uint distColor = 0xC0C0C0;

    PictureBox banner;
    Button btnLang, btnBrowse, btnPreview, btnWhats, btnLicense, btnBefore, btnInstall;
    TextBox txtGame;
    Label lblFolder, lblReticle, lblMods, lblZoom, lblCloseWot, lblDetails, lblDesc, lblLicHead, lblLic, lblHp, lblRetNote;
    RadioButton rbStd, rbBrs;
    Panel listPanel;
    ComboBox cbZoom, cbHp;
    bool building = true;

    public MainForm() {
        Theme.StyleForm(this);
        StartPosition = FormStartPosition.CenterScreen;
        ShowInTaskbar = true;
        MinimizeBox = true;
        ClientSize = new Size(880, 690);
        AutoScaleMode = AutoScaleMode.Dpi;
        AutoScaleDimensions = new SizeF(96F, 96F);

        // banner
        var bp = new Panel();
        bp.SetBounds(16, 16, 848, 66);
        bp.BackColor = Theme.Panel;
        bp.BorderStyle = BorderStyle.FixedSingle;
        Controls.Add(bp);
        banner = new PictureBox();
        banner.Dock = DockStyle.Fill;
        banner.SizeMode = PictureBoxSizeMode.Zoom;
        banner.Image = Assets.Load("brand.png");
        banner.BackColor = Theme.Panel;
        bp.Controls.Add(banner);
        btnLang = Theme.MakeButton("", 760, 22, 96, 24, false);
        btnLang.Click += delegate { ShowLangMenu(); };
        Controls.Add(btnLang);
        btnLang.BringToFront();

        // folder row
        lblFolder = Theme.MakeLabel("", 16, 92, 600, 20, false, 9f);
        Controls.Add(lblFolder);
        txtGame = new TextBox();
        txtGame.SetBounds(16, 114, 640, 26);
        txtGame.BackColor = Theme.Panel;
        txtGame.ForeColor = Theme.Text;
        txtGame.BorderStyle = BorderStyle.FixedSingle;
        txtGame.Font = Theme.F(9.5f, false);
        txtGame.Text = DefaultGameDir();
        Controls.Add(txtGame);
        btnBrowse = Theme.MakeButton("", 664, 112, 200, 30, false);
        btnBrowse.Click += delegate {
            using (var fb = new FolderBrowserDialog()) {
                fb.Description = "World of Tanks";
                fb.SelectedPath = txtGame.Text;
                if (fb.ShowDialog(this) == DialogResult.OK) txtGame.Text = fb.SelectedPath;
            }
        };
        Controls.Add(btnBrowse);

        // left column
        lblReticle = Theme.MakeLabel("", 16, 152, 420, 20, false, 9f);
        Controls.Add(lblReticle);
        var rp = new Panel();
        rp.SetBounds(16, 174, 420, 92);
        rp.BackColor = Theme.Panel;
        rp.BorderStyle = BorderStyle.FixedSingle;
        Controls.Add(rp);
        rbStd = MakeRadio(10, 6, 396);
        rbBrs = MakeRadio(10, 28, 396);
        rbStd.CheckedChanged += delegate { if (rbStd.Checked) reticle = 0; };
        rbBrs.CheckedChanged += delegate { if (rbBrs.Checked) reticle = 1; };
        rp.Controls.Add(rbStd);
        rp.Controls.Add(rbBrs);
        lblRetNote = Theme.MakeLabel("", 28, 50, 390, 38, false, 7.5f);
        rp.Controls.Add(lblRetNote);

        lblMods = Theme.MakeLabel("", 16, 272, 420, 20, false, 9f);
        Controls.Add(lblMods);
        listPanel = new Panel();
        listPanel.SetBounds(16, 294, 420, 240);
        listPanel.BackColor = Theme.Panel;
        listPanel.BorderStyle = BorderStyle.FixedSingle;
        listPanel.AutoScroll = true;
        Controls.Add(listPanel);
        for (int i = 0; i < Data.Mods.Length; i++) AddRow(i);

        lblZoom = Theme.MakeLabel("", 16, 546, 280, 26, false, 9f);
        lblZoom.TextAlign = ContentAlignment.MiddleLeft;
        Controls.Add(lblZoom);
        cbZoom = MakeCombo(326, 546, 110);
        for (int m = 100; m <= 400; m += 100) cbZoom.Items.Add(m + " m");
        cbZoom.SelectedIndexChanged += delegate { if (cbZoom.SelectedIndex >= 0) zoom = (cbZoom.SelectedIndex + 1) * 100; };
        Controls.Add(cbZoom);
        lblCloseWot = Theme.MakeLabel("", 16, 580, 420, 100, false, 8f);
        Controls.Add(lblCloseWot);

        // right column
        lblDetails = Theme.MakeLabel("", 452, 152, 412, 20, false, 9f);
        Controls.Add(lblDetails);
        var dp = new Panel();
        dp.SetBounds(452, 174, 412, 140);
        dp.BackColor = Theme.Panel;
        dp.BorderStyle = BorderStyle.FixedSingle;
        Controls.Add(dp);
        lblDesc = Theme.MakeLabel("", 8, 6, 394, 128, false, 11f);
        dp.Controls.Add(lblDesc);
        btnPreview = Theme.MakeButton("", 452, 322, 203, 28, false);
        btnPreview.Click += delegate { OnPreview(); };
        Controls.Add(btnPreview);
        btnWhats = Theme.MakeButton("", 661, 322, 203, 28, false);
        btnWhats.Click += delegate { using (var f = new TextForm(Data.T("whatsNew"), Data.Whats())) f.ShowDialog(this); };
        Controls.Add(btnWhats);
        lblLicHead = Theme.MakeLabel("", 452, 362, 412, 20, false, 9f);
        lblLicHead.ForeColor = Theme.Green;
        Controls.Add(lblLicHead);
        var lp = new Panel();
        lp.SetBounds(452, 384, 412, 140);
        lp.BackColor = Theme.Panel;
        lp.BorderStyle = BorderStyle.FixedSingle;
        Controls.Add(lp);
        lblLic = Theme.MakeLabel("", 8, 6, 394, 128, false, 7.5f);
        lp.Controls.Add(lblLic);
        btnLicense = Theme.MakeButton("", 452, 532, 412, 28, false);
        btnLicense.Click += delegate { using (var f = new TextForm(Data.T("readLic"), Data.LicenseText)) f.ShowDialog(this); };
        Controls.Add(btnLicense);
        lblHp = Theme.MakeLabel("", 452, 568, 412, 20, false, 9f);
        Controls.Add(lblHp);
        cbHp = MakeCombo(452, 590, 412);
        cbHp.SelectedIndexChanged += delegate { if (cbHp.SelectedIndex >= 0) hpCb = cbHp.SelectedIndex == 1; };
        Controls.Add(cbHp);
        btnBefore = Theme.MakeButton("", 452, 634, 203, 38, false);
        btnBefore.Click += delegate { using (var f = new TextForm(Data.T("before"), Data.Before())) f.ShowDialog(this); };
        Controls.Add(btnBefore);
        btnInstall = Theme.MakeButton("", 661, 634, 203, 38, true);
        btnInstall.Font = Theme.F(10f, true);
        btnInstall.Click += delegate { OnInstall(); };
        Controls.Add(btnInstall);

        building = false;
        FormClosing += delegate { SaveSettings(); };
        ApplySavedOrDefaults();
        RefreshTexts();
    }

    RadioButton MakeRadio(int x, int y, int w) {
        var r = new RadioButton();
        r.SetBounds(x, y, w, 20);
        r.ForeColor = Theme.Text;
        r.BackColor = Color.Transparent;
        r.Font = Theme.F(9f, false);
        return r;
    }

    ComboBox MakeCombo(int x, int y, int w) {
        var c = new ComboBox();
        c.SetBounds(x, y, w, 26);
        c.DropDownStyle = ComboBoxStyle.DropDownList;
        c.FlatStyle = FlatStyle.Flat;
        c.BackColor = Theme.Panel;
        c.ForeColor = Theme.Text;
        c.Font = Theme.F(9f, false);
        return c;
    }

    static string DefaultGameDir() {
        string[] cands = { @"C:\Games\World_of_Tanks_EU", @"C:\Games\World_of_Tanks", @"C:\Program Files (x86)\World_of_Tanks_EU" };
        foreach (string p in cands) if (File.Exists(Path.Combine(p, "WorldOfTanks.exe"))) return p;
        return cands[0];
    }

    void AddRow(int i) {
        Mod m = Data.Mods[i];
        var r = new Row();
        r.M = m;
        r.P = new Panel();
        r.P.SetBounds(0, i * 28, 400, 28);
        r.P.BackColor = Theme.Panel;
        r.Cb = new CheckBox();
        r.Cb.SetBounds(8, 3, 340, 22);
        r.Cb.ForeColor = Theme.Text;
        r.Cb.BackColor = Color.Transparent;
        r.Cb.Font = Theme.F(9f, false);
        r.Cb.AutoEllipsis = true;
        r.Cb.Checked = m.On && m.Avail;
        r.Cb.Enabled = m.Avail;
        int idx = i;
        r.Cb.CheckedChanged += delegate { if (!building) m.On = r.Cb.Checked; };
        r.Cb.Click += delegate { Select(idx); };
        r.P.Click += delegate { Select(idx); };
        r.Info = Theme.MakeButton("i", 366, 3, 22, 22, false);
        r.Info.ForeColor = Theme.Green;
        r.Info.Font = Theme.F(8f, true);
        r.Info.Padding = new Padding(0);
        r.Info.Click += delegate {
            Select(idx);
            using (var f = new TextForm(Data.ModName(m), Data.ModDetail(m))) f.ShowDialog(this);
        };
        r.P.Controls.Add(r.Cb);
        r.P.Controls.Add(r.Info);
        listPanel.Controls.Add(r.P);
        rows.Add(r);
    }

    void Select(int i) {
        sel = i;
        for (int k = 0; k < rows.Count; k++) rows[k].P.BackColor = k == sel ? Theme.Sel : Theme.Panel;
        UpdateDetails();
    }

    void UpdateDetails() {
        if (sel < 0) {
            lblDesc.Text = Data.T("pickMod");
            btnPreview.Visible = false;
            return;
        }
        Mod m = Data.Mods[sel];
        lblDesc.Text = Data.ModShort(m);
        bool show = m.HasCfg || m.Preview != null;
        btnPreview.Visible = show;
        btnPreview.Text = m.HasCfg ? Data.T("sizeCol") : Data.T("preview");
    }

    void OnPreview() {
        if (sel < 0) return;
        Mod m = Data.Mods[sel];
        if (m.HasCfg) {
            using (var d = new DistForm(Data.ModName(m), distSize, distColor)) {
                if (d.ShowDialog(this) == DialogResult.OK) { distSize = d.SizeValue; distColor = d.ColorRef; }
            }
        } else if (m.Preview != null) {
            using (var d = new ImageForm(m)) d.ShowDialog(this);
        }
    }

    void ShowLangMenu() {
        var menu = new ContextMenuStrip();
        for (int i = 0; i < Data.LangNames.Length; i++) {
            int idx = i;
            var it = new ToolStripMenuItem(Data.LangNames[i]);
            it.Checked = i == Data.Lang;
            it.Click += delegate { Data.Lang = idx; RefreshTexts(); };
            menu.Items.Add(it);
        }
        menu.Show(btnLang, new Point(0, btnLang.Height));
    }

    public void RefreshTexts() {
        Text = "L4mp Installer " + Data.AppVer + " | WoT EU " + Data.GameVer;
        btnLang.Text = Data.LangNames[Data.Lang];
        lblFolder.Text = Data.T("folder");
        btnBrowse.Text = Data.T("browse");
        lblReticle.Text = Data.T("reticle");
        rbStd.Text = Data.T("retStd");
        rbBrs.Text = Data.T("retBrs");
        lblRetNote.Text = Data.T("retNote");
        lblMods.Text = Data.T("mods");
        foreach (var r in rows) r.Cb.Text = Data.ModName(r.M);
        lblZoom.Text = Data.T("zoomMax");
        lblCloseWot.Text = Data.T("closeWot");
        lblDetails.Text = Data.T("details");
        btnWhats.Text = Data.T("whatsNew");
        lblLicHead.Text = Data.T("licHead");
        lblLic.Text = Data.T("lic1") + "\n\n" + Data.T("lic2") + "\n\n" + Data.T("lic3");
        btnLicense.Text = Data.T("readLic");
        lblHp.Text = Data.T("hpColors");
        int keep = cbHp.SelectedIndex;
        cbHp.Items.Clear();
        cbHp.Items.Add(Data.T("hpStd"));
        cbHp.Items.Add(Data.T("hpCb"));
        cbHp.SelectedIndex = hpCb ? 1 : 0;
        btnBefore.Text = Data.T("before");
        btnInstall.Text = Data.T("install");
        UpdateDetails();
    }

    void ApplySavedOrDefaults() {
        rbBrs.Checked = reticle == 1;
        rbStd.Checked = reticle == 0;
        cbZoom.SelectedIndex = zoom / 100 - 1;
    }

    // applies saved choices; returns true when a language was saved
    public bool LoadSaved() {
        SavedSettings s = SettingsStore.Load();
        if (s == null) return false;
        building = true;
        Data.Lang = s.lang;
        if (s.reticle == 0 || s.reticle == 1) reticle = s.reticle;
        if (s.zoom == 100 || s.zoom == 200 || s.zoom == 300 || s.zoom == 400) zoom = s.zoom;
        hpCb = s.hpCb;
        if (s.distSize >= 8 && s.distSize <= 40) distSize = s.distSize;
        if (s.distColor >= 0 && s.distColor <= 0xFFFFFF) distColor = (uint)s.distColor;
        if (!string.IsNullOrEmpty(s.game)) txtGame.Text = s.game;
        if (s.mods != null) {
            foreach (var r in rows) {
                bool v;
                if (s.mods.TryGetValue(r.M.Id, out v) && r.M.Avail) { r.M.On = v; r.Cb.Checked = v; }
            }
        }
        building = false;
        ApplySavedOrDefaults();
        RefreshTexts();
        return true;
    }

    public static void DetectLanguage() {
        switch (CultureInfo.CurrentUICulture.TwoLetterISOLanguageName) {
            case "pl": Data.Lang = 1; break;
            case "de": Data.Lang = 2; break;
            case "ru": Data.Lang = 3; break;
            case "et": Data.Lang = 4; break;
        }
    }

    void SaveSettings() {
        var s = new SavedSettings();
        s.lang = Data.Lang;
        s.game = txtGame.Text.Trim();
        s.reticle = reticle;
        s.zoom = zoom;
        s.hpCb = hpCb;
        s.distSize = distSize;
        s.distColor = distColor;
        s.mods = new Dictionary<string, bool>();
        foreach (var m in Data.Mods) if (m.Avail) s.mods[m.Id] = m.On;
        SettingsStore.Save(s);
    }

    void OnInstall() {
        SaveSettings();
        var plan = new Plan();
        plan.Game = txtGame.Text.Trim();
        plan.Reticle = reticle;
        plan.Zoom = zoom;
        plan.HpCb = hpCb;
        plan.DistSize = distSize;
        plan.DistColor = distColor;
        foreach (var m in Data.Mods) plan.On[m.Id] = m.On && m.Avail;
        using (var f = new InstallForm(plan)) {
            f.ShowDialog(this);
            if (f.Success) Close();
        }
    }
}
}
