package org.reloq.tts;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.io.ByteArrayOutputStream;
import java.util.Arrays;

public final class VolumeGainTest {
    private static void require(boolean value,String what) {
        if(!value)throw new AssertionError(what);
    }
    private static byte[] render(byte[] input,int rate,int step,int db) throws Exception {
        VolumeGain gain=new VolumeGain(db,rate);
        ByteArrayOutputStream output=new ByteArrayOutputStream();
        for(int at=0;at<input.length;at+=step)
            output.write(gain.process(Arrays.copyOfRange(input,at,Math.min(input.length,at+step))));
        output.write(gain.finish());
        return output.toByteArray();
    }
    public static void main(String[] arguments) throws Exception {
        for(int db:new int[]{3,6,9,12,16})for(int rate:new int[]{8000,11025,16000,22050,32000,44100,48000}) {
            int count=rate/2;
            short[] source=new short[count];
            Arrays.fill(source,(short)1000);
            source[count/3]=32767;source[count/3+1]=-32768;
            byte[] pcm=new byte[count*2];
            ByteBuffer.wrap(pcm).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().put(source);
            byte[] whole=render(pcm,rate,pcm.length,db),chunked=render(pcm,rate,26,db);
            require(Arrays.equals(whole,chunked),"block-independent output at "+rate);
            require(whole.length==pcm.length,"no lost samples at "+rate);
            short[] result=new short[count];
            ByteBuffer.wrap(whole).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(result);
            require(result[0]==Math.round(1000*Math.pow(10.0,db/20.0)),"quiet signal at "+db+" dB");
            for(short value:result)require(Math.abs((int)value)<=29203,"limiter ceiling");
            VolumeGain latency=new VolumeGain(db,rate);
            int lookahead=rate*2/1000;
            require(latency.process(new byte[(lookahead+1)*2]).length==2,"first output after 2 ms");
            require(latency.finish().length==lookahead*2,"final lookahead flushed");
        }
        System.out.println("VolumeGain: streaming gain, ceiling, chunk boundaries and latency passed");
    }
}
