package main
import("archive/zip";"bytes";"fmt";"io";"os";"path/filepath")
func ensureStockThemes(root string)error{
 b,e:=assets.ReadFile("web/var-themes.zip");if e!=nil{return nil}
 dest:=filepath.Join(root,"assets","go-stock")
 if v,e:=os.ReadFile(filepath.Join(dest,"version.txt"));e==nil&&string(v)==version{
  ready:=true;for k:=range themes{if _,e:=themeFiles(root,k);e!=nil{ready=false;break}};if ready{return nil}
 }
 base:=filepath.Dir(dest);if e=os.MkdirAll(base,0755);e!=nil{return e}
 stage,e:=os.MkdirTemp(base,".stock-");if e!=nil{return e};cleanup:=true;defer func(){if cleanup{os.RemoveAll(stage)}}()
 payload:=filepath.Join(stage,"files");if e=os.Mkdir(payload,0755);e!=nil{return e}
 wanted:=map[string]bool{};for k:=range themes{p:="";if k!="bundesliga"{p="themes/"+k+"/"};wanted[p+"var_intro.mp4"]=true;wanted[p+"replay_overlay.png"]=true}
 z,e:=zip.NewReader(bytes.NewReader(b),int64(len(b)));if e!=nil{return e}
 for _,f:=range z.File{if !wanted[f.Name]||!f.Mode().IsRegular()||f.UncompressedSize64>16<<20{return fmt.Errorf("Неверный файл темы: %s",f.Name)}
  p:=filepath.Join(payload,filepath.FromSlash(f.Name));if e=os.MkdirAll(filepath.Dir(p),0755);e!=nil{return e}
  r,e:=f.Open();if e!=nil{return e};out,e:=os.Create(p);if e!=nil{r.Close();return e};n,e:=io.Copy(out,io.LimitReader(r,int64(f.UncompressedSize64)+1));ce:=out.Close();r.Close();if e!=nil{return e};if ce!=nil{return ce};if uint64(n)!=f.UncompressedSize64{return fmt.Errorf("Повреждён файл темы")};delete(wanted,f.Name)
 };if len(wanted)!=0{return fmt.Errorf("В сборке не хватает тем")};if e=os.WriteFile(filepath.Join(payload,"version.txt"),[]byte(version),0600);e!=nil{return e}
 prev:=filepath.Join(stage,"old");had:=false;if _,e=os.Stat(dest);e==nil{if e=os.Rename(dest,prev);e!=nil{return e};had=true}else if !os.IsNotExist(e){return e}
 if e=os.Rename(payload,dest);e!=nil{if had{if re:=os.Rename(prev,dest);re!=nil{cleanup=false;return fmt.Errorf("Не удалось вернуть темы (%s): %v / %w",prev,re,e)}};return e};return nil
}
