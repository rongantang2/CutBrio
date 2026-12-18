// Optional Windows sound-pack preferences. All writes go through the same CutBrio API as MCP.
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Drawing;
using System.Media;
using System.Windows.Forms;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Collections.Generic;
using System.Web.Script.Serialization;

class SoundSettings : Form {
    static string root = AppDomain.CurrentDomain.BaseDirectory;
    static string Call(params string[] args) {
        var info = new ProcessStartInfo {
            FileName = Path.Combine(root, "CutBrio.exe"), WorkingDirectory = root,
            Arguments = string.Join(" ", args.Select(Quote).ToArray()),
            CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true,
            RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        using (var p=Process.Start(info)) {
            var error=p.StandardError.ReadToEndAsync();
            string result=p.StandardOutput.ReadToEnd();
            p.WaitForExit();
            if(p.ExitCode!=0)throw new Exception(result+error.Result);
            return result;
        }
    }
    static string Quote(string x) {
        if (x.Contains("\""))throw new ArgumentException("文件路径无效");
        return "\""+x+new string('\\',x.Length-x.TrimEnd('\\').Length)+"\"";
    }
    static Dictionary<string,object> Read(params string[] args) {
        return new JavaScriptSerializer {MaxJsonLength=16777216}.Deserialize<Dictionary<string,object>>(Call(args));
    }
    readonly ListView sounds = new ListView();
    readonly Label desc = new Label(), status = new Label();
    readonly TextBox filter = new TextBox();
    readonly SoundPlayer player = new SoundPlayer();
    readonly string temporary = Path.Combine(Path.GetTempPath(),"CutBrio-"+Guid.NewGuid().ToString("N")+".wav");
    Dictionary<string,object> rows;
    bool busy;
    Control ButtonFor(string text, Action click) {
        var b=new Button {Text=text,AutoSize=true,Height=36,Padding=new Padding(7,2,7,2)};
        b.Click+=delegate{ if(!busy)click(); };
        return b;
    }
    SoundSettings() {
        Text="CutBrio  ·  音效设置";
        Font=new Font("Microsoft YaHei UI",10);
        ClientSize=new Size(854,580);
        MinimumSize=new Size(770,460);
        StartPosition=FormStartPosition.CenterScreen;
        var layout=new TableLayoutPanel {Dock=DockStyle.Fill,ColumnCount=1,RowCount=6,Padding=new Padding(16)};
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        foreach(int h in new[]{42,42,52,38,0,50})
            layout.RowStyles.Add(new RowStyle(h==0?SizeType.Percent:SizeType.Absolute,h==0?100:h));
        layout.Controls.Add(new Label {Text="音效库",Dock=DockStyle.Fill,Font=new Font(Font,FontStyle.Bold),TextAlign=ContentAlignment.MiddleLeft});
        desc.Dock=DockStyle.Fill;
        desc.AutoEllipsis=true;
        layout.Controls.Add(desc);
        var bar=new FlowLayoutPanel {Dock=DockStyle.Fill,WrapContents=false,AutoScroll=true};
        bar.Controls.Add(ButtonFor("添加文件",Pick));
        bar.Controls.Add(ButtonFor("导入整个文件夹",delegate{Folder(false);}));
        bar.Controls.Add(ButtonFor("设置用户包目录",delegate{Folder(true);}));
        bar.Controls.Add(ButtonFor("恢复默认目录",delegate{Run(delegate{Call("sound_settings","--reset");return "已恢复默认目录，原文件保持不变。";});}));
        bar.Controls.Add(ButtonFor("试听",Preview));
        bar.Controls.Add(ButtonFor("停止",player.Stop));
        layout.Controls.Add(bar);
        var search=new FlowLayoutPanel {Dock=DockStyle.Fill};
        search.Controls.Add(new Label {Text="搜索名称或编号",AutoSize=true,Margin=new Padding(0,6,12,0)});
        filter.Width=310;
        filter.TextChanged+=delegate{ShowList();};
        search.Controls.Add(filter);
        layout.Controls.Add(search);
        sounds.View=View.Details;
        sounds.FullRowSelect=true;
        sounds.MultiSelect=false;
        sounds.HideSelection=false;
        sounds.Dock=DockStyle.Fill;
        sounds.Columns.Add("名称",210);
        sounds.Columns.Add("分类",135);
        sounds.Columns.Add("时长",90);
        sounds.Columns.Add("调用编号",330);
        sounds.DoubleClick+=delegate{Preview();};
        layout.Controls.Add(sounds);
        status.Dock=DockStyle.Fill;
        status.TextAlign=ContentAlignment.MiddleLeft;
        layout.Controls.Add(status);
        Controls.Add(layout);
        Shown+=delegate{Run(delegate{return "双击试听。添加音效将复制文件，设置目录只切换音效包位置。";});};
        FormClosing+=delegate(object sender,FormClosingEventArgs e){if(busy){e.Cancel=true;return;} ClearAudio();};
    }
    void ClearAudio(){
        player.Stop();player.Stream=null;
        if(File.Exists(temporary))File.Delete(temporary);
    }
    void ShowList(){
        if(rows==null)return;
        sounds.BeginUpdate();
        sounds.Items.Clear();
        foreach(var row in rows){
            var d=(Dictionary<string,object>)row.Value;
            if((d["name"]+" "+d["category"]+" "+row.Key).IndexOf(filter.Text,StringComparison.OrdinalIgnoreCase)<0)continue;
            sounds.Items.Add(new ListViewItem(new[]{(string)d["name"],(string)d["category"],Convert.ToDouble(d["seconds"]).ToString("0.00")+" 秒",row.Key}){Tag=row.Key});
        }
        sounds.EndUpdate();
    }
    async void Run(Func<string> action){
        if(busy)return;
        busy=true;UseWaitCursor=true;
        status.Text="正在检查音效文件…";
        try{
            string msg=await Task.Run(action);
            var path=await Task.Run(()=>Read("sound_settings"));
            rows=await Task.Run(()=>Read("sounds"));
            desc.Text="共 "+rows.Count+" 项    用户包目录    "+path["folder"];
            ShowList();
            status.Text=msg;
        }catch(Exception e){status.Text=e.Message;MessageBox.Show(e.Message,Text);}
        finally{busy=false;UseWaitCursor=false;}
    }
    void Pick(){
        using(var dlg=new OpenFileDialog {Title="添加音效到用户包",Multiselect=true,
             Filter="音频文件|*.mp3;*.wav;*.m4a;*.aac;*.flac;*.ogg;*.opus;*.aif;*.aiff;*.wma"}){
            if(dlg.ShowDialog()==DialogResult.OK)Add(dlg.FileNames);
        }
    }
    void Folder(bool set){
        using(var dlg=new FolderBrowserDialog{Description=set?"选择新的用户音效包目录，已有文件不移动":"递归导入文件夹中的音频文件"}){
            if(dlg.ShowDialog()!=DialogResult.OK)return;
            var path=dlg.SelectedPath;
            if(set)Run(delegate{Call("sound_settings","--folder",path);return "用户音效包目录已更新。";});
            else Add(new[]{path});
        }
    }
    void Add(string[] files){
        Run(delegate{
            int added=0,skipped=0,failed=0;
            string reason="";
            foreach(var file in files){
                var result=Read("sound_add",file);
                added+=((System.Collections.IList)result["added"]).Count;
                skipped+=((System.Collections.IList)result["skipped"]).Count;
                var errors=(System.Collections.IList)result["failed"];
                failed+=errors.Count;
                if(errors.Count>0)reason="  "+((Dictionary<string,object>)errors[0])["reason"];
            }
            return "已添加 "+added+" 项，重复跳过 "+skipped+" 项，失败 "+failed+" 项。"+reason;
        });
    }
    async void Preview(){
        if(busy||sounds.SelectedItems.Count==0)return;
        busy=true;
        try{
            ClearAudio();
            string code=(string)sounds.SelectedItems[0].Tag;
            await Task.Run(()=>Call("sound_preview",temporary,"--sound",code));
            player.Stream=new MemoryStream(File.ReadAllBytes(temporary));
            player.Play();
            status.Text="正在试听  "+code;
        }catch(Exception e){status.Text=e.Message;}
        finally{busy=false;}
    }
    [STAThread] static int Main(string[] args){
        if(args.Length==1&&args[0]=="--check")
            return Read("sounds").Count>=80 && Read("sound_settings").ContainsKey("folder")?0:1;
        Application.EnableVisualStyles();
        Application.Run(new SoundSettings());
        return 0;
    }
}
