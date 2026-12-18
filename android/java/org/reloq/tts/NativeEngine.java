package org.reloq.tts;

final class NativeEngine {
    static { System.loadLibrary("reloq_android"); }
    private NativeEngine() {}
    static native long create();
    static native String filterSSML(String text);
    static native boolean isEmoji(int codepoint);
    private static native byte[] symbolNameUtf8(int codepoint,int dialect);
    static String symbolName(int codepoint,int dialect) {
        byte[] name=symbolNameUtf8(codepoint,dialect);
        return name==null?null:new String(name,java.nio.charset.StandardCharsets.UTF_8);
    }
    // The JNI transport calls write(byte[]) and isCancelled() on the sink by
    // name, so any object with those methods works; PcmQueue is one option.
    private static native boolean synthesizeImpl(long context, int dialect, int[] controls,
                                                  byte[] utf8, Object sink, boolean guarded);
    static boolean synthesize(long context,int dialect,int[] controls,byte[] utf8,Object sink) {
        return synthesizeImpl(context,dialect,controls,utf8,sink,false);
    }
    static boolean synthesize(long context,int dialect,int[] controls,byte[] utf8,Object sink,boolean guarded) {
        return synthesizeImpl(context,dialect,controls,utf8,sink,guarded);
    }
    static native void stop(long context, PcmQueue sink);
    static native void dictionary(long context,String path);
    static native void destroy(long context);
}
