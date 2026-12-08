"""Exercise the actual Android update offer with host UI stubs."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STUBS = {
    'android/content/DialogInterface.java': '''package android.content; public interface DialogInterface {
      interface OnClickListener {void onClick(DialogInterface dialog,int which);}
      interface OnShowListener {void onShow(DialogInterface dialog);} }''',
    'android/app/Activity.java': '''package android.app; public class Activity {
      public String getString(int id,Object... args) {
        switch(id) {case 1:return "Version "+args[0]+" is available.";
          case 2:return "Release notes";case 3:return "No release notes are available.";
          default:throw new AssertionError(id);} } }''',
    'android/view/accessibility/AccessibilityEvent.java': '''package android.view.accessibility;
      public class AccessibilityEvent {public static final int TYPE_VIEW_FOCUSED=8;}''',
    'android/widget/Button.java': '''package android.widget; public class Button {
      public boolean focused;public int event;public boolean requestFocus(){focused=true;return true;}
      public void sendAccessibilityEvent(int value){event=value;} }''',
    'android/app/AlertDialog.java': '''package android.app;
      import android.content.DialogInterface;import android.widget.Button;
      public class AlertDialog implements DialogInterface {
        public static final int BUTTON_POSITIVE=-1;
        public String title,message;public int positiveId,negativeId;public boolean shown;
        public OnClickListener positive,negative;public OnShowListener onShow;public final Button button=new Button();
        public void setOnShowListener(OnShowListener listener){onShow=listener;}
        public Button getButton(int which){if(which!=BUTTON_POSITIVE)throw new AssertionError();return button;}
        public void show(){shown=true;if(onShow!=null)onShow.onShow(this);}
        public static class Builder {private final AlertDialog result=new AlertDialog();
          public Builder(Activity a){} public Builder setTitle(String s){result.title=s;return this;}
          public Builder setMessage(String s){result.message=s;return this;}
          public Builder setPositiveButton(int id,OnClickListener f){result.positiveId=id;result.positive=f;return this;}
          public Builder setNegativeButton(int id,OnClickListener f){result.negativeId=id;result.negative=f;return this;}
          public AlertDialog create(){return result;} } }''',
    'org/reloq/tts/R.java': '''package org.reloq.tts; final class R {static final class string {
      static final int version_available=1,release_notes=2,no_release_notes=3,download_update=4,not_now=5;} }''',
    'org/reloq/tts/OfferTest.java': '''package org.reloq.tts;
      import android.app.*;import android.view.accessibility.AccessibilityEvent;
      public class OfferTest {public static void main(String[] args) {
        Activity activity=new Activity();int[] downloads={0};
        UpdateData.Package update=new UpdateData.Package("n","2.4.1","u","h",1,1,1,"First change.\\nSecond change.");
        AlertDialog offer=UpdateOffer.show(activity,update,() -> downloads[0]++);
        if(!offer.shown||!offer.title.contains("2.4.1")||!offer.message.contains("First change.")||
           !offer.message.contains("Second change.")||offer.positiveId!=4||offer.negativeId!=5||
           !offer.button.focused||offer.button.event!=AccessibilityEvent.TYPE_VIEW_FOCUSED||downloads[0]!=0)
          throw new AssertionError("Offer details or initial focus");
        if(offer.negative!=null)offer.negative.onClick(offer,0);
        if(downloads[0]!=0)throw new AssertionError("Postponing started the download");
        offer.positive.onClick(offer,0);
        if(downloads[0]!=1)throw new AssertionError("Download button did not act");
        AlertDialog empty=UpdateOffer.show(activity,update.withNotes(""),() -> downloads[0]++);
        if(!empty.message.contains("No release notes are available."))throw new AssertionError("Missing fallback");
        System.out.println("Android update offer: notes, initial focus, download and postponement passed");
      } }''',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--java-home', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='reloq-update-offer-') as tmp:
        root = Path(tmp)
        for path, content in STUBS.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding='utf8')
        actual = ROOT / 'android/java/org/reloq/tts'
        sources = list(root.rglob('*.java')) + [actual / 'UpdateData.java', actual / 'UpdateOffer.java']
        subprocess.run([str(args.java_home / 'bin/javac'), '-encoding', 'UTF-8', '-d', str(root),
                        *map(str, sources)], check=True)
        subprocess.run([str(args.java_home / 'bin/java'), '-cp', str(root), 'org.reloq.tts.OfferTest'],
                       check=True, timeout=30)


if __name__ == '__main__':
    main()
