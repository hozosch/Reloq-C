package org.reloq.tts;

import android.app.Activity;
import android.app.AlertDialog;
import android.view.accessibility.AccessibilityEvent;
import android.widget.Button;

/** Foreground update offer shared by a manual check and a tapped notification. */
final class UpdateOffer {
    static AlertDialog show(Activity activity,UpdateData.Package update,Runnable download) {
        String notes=update.releaseNotes.isEmpty()?activity.getString(R.string.no_release_notes):update.releaseNotes;
        AlertDialog offer=new AlertDialog.Builder(activity)
            .setTitle(activity.getString(R.string.version_available,update.version))
            .setMessage(activity.getString(R.string.release_notes)+"\n\n"+notes)
            .setPositiveButton(R.string.download_update,(dialog,which) -> download.run())
            .setNegativeButton(R.string.not_now,null).create();
        offer.setOnShowListener(dialog -> {
            Button button=offer.getButton(AlertDialog.BUTTON_POSITIVE);
            button.requestFocus();
            button.sendAccessibilityEvent(AccessibilityEvent.TYPE_VIEW_FOCUSED);
        });
        offer.show();return offer;
    }
}
