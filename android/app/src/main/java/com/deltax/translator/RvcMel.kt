package com.deltax.translator
import kotlin.math.*

object RvcMel {
    private const val N = 1024
    private const val HOP = 160
    private const val BINS = 128
    private fun mel(hz: Double): Double = if (hz < 1000) hz / (200.0/3) else 15 + ln(hz/1000)/(ln(6.4)/27)
    private fun hz(m: Double): Double = if (m < 15) m*(200.0/3) else 1000*exp((m-15)*ln(6.4)/27)
    private val edges = DoubleArray(BINS+2) { hz(mel(30.0)+(mel(8000.0)-mel(30.0))*it/(BINS+1)) }
    private val filters = Array(BINS) { b -> DoubleArray(N/2+1) { k ->
        val f = k*16000.0/N
        max(0.0,min((f-edges[b])/(edges[b+1]-edges[b]),(edges[b+2]-f)/(edges[b+2]-edges[b+1])))*2/(edges[b+2]-edges[b])
    } }
    private fun fft(re: DoubleArray, im: DoubleArray) {
        var j=0
        for(i in 1 until N) {
            var bit=N shr 1
            while(j and bit != 0) { j=j xor bit; bit=bit shr 1 }
            j=j xor bit
            if(i<j) { val a=re[i];re[i]=re[j];re[j]=a;val b=im[i];im[i]=im[j];im[j]=b }
        }
        var len=2
        while(len<=N) {
            for(start in 0 until N step len) for(k in 0 until len/2) {
                val a=-2*PI*k/len; val c=cos(a);val s=sin(a)
                val u=start+k;val v=u+len/2
                val x=re[v]*c-im[v]*s;val y=re[v]*s+im[v]*c
                re[v]=re[u]-x;im[v]=im[u]-y;re[u]+=x;im[u]+=y
            }
            len*=2
        }
    }
    fun compute(pcm: FloatArray): Pair<FloatArray,Int> {
        require(pcm.size > N/2)
        val frames=pcm.size/HOP+1
        val padded=((frames+31)/32)*32
        val result=FloatArray(BINS*padded)
        for(t in 0 until frames) {
            val re=DoubleArray(N) { k ->
                var i=t*HOP+k-N/2
                if(i<0) i=-i
                if(i>=pcm.size) i=2*pcm.size-i-2
                pcm[i.coerceIn(0,pcm.lastIndex)]*(0.5-0.5*cos(2*PI*k/N))
            }
            val im=DoubleArray(N);fft(re,im)
            val mag=DoubleArray(N/2+1) { hypot(re[it],im[it]) }
            for(b in 0 until BINS) {
                var sum=0.0
                for(k in mag.indices) sum+=mag[k]*filters[b][k]
                result[b*padded+t]=ln(max(1e-5,sum)).toFloat()
            }
        }
        return result to padded
    }
}
