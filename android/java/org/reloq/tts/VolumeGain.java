package org.reloq.tts;

import java.io.ByteArrayOutputStream;

/** Streaming sample-peak limiter: 2 ms lookahead and 120 ms release. */
final class VolumeGain {
    private final double gain, release;
    private final int lookahead, ceiling, capacity;
    private final short[] pending;
    private final long[] peakIndices;
    private final int[] peakValues;
    private int pendingHead, pendingCount, peakHead, peakCount;
    private long index, firstIndex;
    private double level=1.0;

    VolumeGain(int db,int sampleRate) {
        if(db<0||db>12||sampleRate<1)throw new IllegalArgumentException();
        gain=Math.pow(10.0,db/20.0);
        lookahead=Math.max(1,sampleRate*2/1000);
        release=Math.exp(-1.0/(0.120*sampleRate));
        ceiling=(int)(Short.MAX_VALUE*Math.pow(10.0,-1.0/20.0));
        capacity=lookahead+2;
        pending=new short[capacity];peakIndices=new long[capacity];peakValues=new int[capacity];
    }
    private void emit(ByteArrayOutputStream out) {
        short sample=pending[pendingHead];
        pendingHead=(pendingHead+1)%capacity;--pendingCount;
        long current=firstIndex++;
        double peak=peakValues[peakHead]*gain;
        double target=peak>ceiling?ceiling/peak:1.0;
        if(target<level)level=Math.max(target,level-(1.0-target)/lookahead);
        else level=Math.min(target,1.0-(1.0-level)*release);
        double magnitude=Math.abs((int)sample)*gain;
        if(magnitude*level>ceiling)level=ceiling/magnitude;
        int value=(int)Math.round(sample*gain*level);
        value=Math.max(-ceiling,Math.min(ceiling,value));
        out.write(value&255);out.write((value>>>8)&255);
        if(peakIndices[peakHead]==current){peakHead=(peakHead+1)%capacity;--peakCount;}
    }
    byte[] process(byte[] block) {
        if(block==null||(block.length&1)!=0)throw new IllegalArgumentException("PCM must contain complete 16-bit samples");
        ByteArrayOutputStream out=new ByteArrayOutputStream(block.length);
        for(int i=0;i<block.length;i+=2) {
            short sample=(short)((block[i]&255)|(block[i+1]<<8));
            int magnitude=Math.abs((int)sample);
            while(peakCount>0&&peakValues[(peakHead+peakCount-1)%capacity]<=magnitude)--peakCount;
            int peakTail=(peakHead+peakCount)%capacity;
            peakIndices[peakTail]=index++;peakValues[peakTail]=magnitude;++peakCount;
            pending[(pendingHead+pendingCount)%capacity]=sample;++pendingCount;
            if(pendingCount>lookahead)emit(out);
        }
        return out.toByteArray();
    }
    byte[] finish() {
        ByteArrayOutputStream out=new ByteArrayOutputStream(pendingCount*2);
        while(pendingCount>0)emit(out);
        return out.toByteArray();
    }
}
