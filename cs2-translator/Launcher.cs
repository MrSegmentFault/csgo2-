using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
class Launcher {
 [STAThread] static int Main(string[] args) {
  try {
   var assembly=Assembly.GetExecutingAssembly();
   string dir=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"CS2Translator",assembly.ManifestModule.ModuleVersionId.ToString());
   if(args.Length==1 && args[0]=="--test") dir=Path.Combine(Path.GetTempPath(),"cs2-check-"+Guid.NewGuid());
   if(!Directory.Exists(dir)){
    string tmp=dir+"-"+Guid.NewGuid();
    Directory.CreateDirectory(tmp);
    using(var stream=assembly.GetManifestResourceStream("runtime"))
    using(var archive=new ZipArchive(stream,ZipArchiveMode.Read)){
      archive.ExtractToDirectory(tmp);
    }
    Directory.Move(tmp,dir);
   }
   bool test=args.Length==1 && args[0]=="--test";
   var info=new ProcessStartInfo(Path.Combine(dir,"pythonw.exe"),"-E -s starter.py"+(test?" --test":(args.Length==1 && args[0]=="--settings"?" --settings":(args.Length==1 && args[0]=="--smoke"?" --smoke":""))));
   info.WorkingDirectory=dir;
   info.EnvironmentVariables["CS2_BUNDLE_PATH"]=assembly.Location;
   info.UseShellExecute=false;
   var child=Process.Start(info);
   child.WaitForExit();
   if(child.ExitCode!=0 && !test) MessageBox.Show("Startup failed. See "+dir);
   return child.ExitCode;
  } catch(Exception e){MessageBox.Show(e.Message);return 1;}
 }
}

