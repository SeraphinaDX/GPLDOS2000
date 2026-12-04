// SPDX-License-Identifier: GPL-3.0-only
// Small independent checks of selected generated p-code effects, not a CPU emulator.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class DosPcodeSmoke extends GhidraScript {
 Map<String,Long> values; Map<Long,Integer> memory; ArrayList<long[]> stores;
 String key(Varnode n){return n.getAddress().getAddressSpace().getName()+":"+n.getOffset();}
 long mask(long value,int size){return size>=8?value:value&((1L<<(size*8))-1);}
 long read(Varnode n){return mask(n.isConstant()?n.getOffset():values.getOrDefault(key(n),0L),n.getSize());}
 void write(Varnode n,long value){if(n!=null)values.put(key(n),mask(value,n.getSize()));}
 long load(long address,int size)throws Exception {long value=0;for(int i=0;i<size;i++){int b=memory.containsKey(address+i)?memory.get(address+i):(currentProgram.getMemory().getByte(toAddr(address+i))&255);value|=((long)b)<<(8*i);}return value;}
 void execute(Instruction ins,int wantedStores)throws Exception {
  for(PcodeOp op:ins.getPcode()) {
   int kind=op.getOpcode();Varnode out=op.getOutput();
   if(kind==PcodeOp.COPY||kind==PcodeOp.INT_ZEXT)write(out,read(op.getInput(0)));
   else if(kind==PcodeOp.INT_SUB)write(out,read(op.getInput(0))-read(op.getInput(1)));
   else if(kind==PcodeOp.INT_ADD)write(out,read(op.getInput(0))+read(op.getInput(1)));
   else if(kind==PcodeOp.INT_LEFT)write(out,read(op.getInput(0))<<read(op.getInput(1)));
   else if(kind==PcodeOp.INT_RIGHT)write(out,read(op.getInput(0))>>>read(op.getInput(1)));
   else if(kind==PcodeOp.INT_OR)write(out,read(op.getInput(0))|read(op.getInput(1)));
   else if(kind==PcodeOp.INT_AND)write(out,read(op.getInput(0))&read(op.getInput(1)));
   else if(kind==PcodeOp.CALLOTHER) {if(read(op.getInput(0))!=0||op.getNumInputs()!=3)throw new Exception("Unsupported userop "+op);write(out,(read(op.getInput(1))<<4)+read(op.getInput(2)));}
   else if(kind==PcodeOp.LOAD)write(out,load(read(op.getInput(1)),out.getSize()));
   else if(kind==PcodeOp.STORE) {
    long a=read(op.getInput(1)),v=read(op.getInput(2));int size=op.getInput(2).getSize();stores.add(new long[]{a,v,size});for(int i=0;i<size;i++)memory.put(a+i,(int)((v>>(8*i))&255));
    if(stores.size()==wantedStores)return;
   }
   else if(kind==PcodeOp.CALL||kind==PcodeOp.CALLIND)return;
   else throw new Exception("Unsupported pcode before checked store: "+op);
  }
 }
 public void run()throws Exception {
  File out=new File(getScriptArgs()[0]);out.mkdirs();int passed=0,total=0;
  try(PrintWriter p=new PrintWriter(new File(out,"effects.csv"),StandardCharsets.UTF_8)) {
   p.println("ip,instruction,passed,observed_stores,detail");
   for(int ip:new int[]{0x12,0x47,0x4c5,0x5f69,0x5f9b,0x7a0c}) {
    values=new HashMap<>();memory=new HashMap<>();stores=new ArrayList<>();
    for(String name:new String[]{"CS","DS","ES","SS","SP","AX"}) {
     long value=name.equals("CS")?0x11f3:name.equals("DS")?0xf98:name.equals("ES")?0x2222:name.equals("SS")?0x11b3:name.equals("SP")?0x400:0x1234;
     values.put("register:"+currentProgram.getRegister(name).getOffset(),value);
    }
    Instruction ins=getInstructionAt(toAddr("11f3:"+Integer.toHexString(ip)));boolean ok=false;String detail="";
    try {
     int wanted=ip==0x4c5?2:1;execute(ins,wanted);
     long address=ip==0x12?0xff0f:ip==0x5f9b?0x17d10:ip==0x7a0c?0x19929:0x11f2e;
     long expected=ip==0x12?0x2222:ip==0x47?0x4a:ip==0x5f69||ip==0x4c5?0x11f3:ip==0x5f9b?0x80:8;
     ok=stores.size()==wanted&&stores.get(0)[0]==address&&stores.get(0)[1]==expected;
     if(ip==0x4c5)ok=ok&&stores.get(1)[0]==0x11f2c&&stores.get(1)[1]==0x4c9;
    } catch(Exception e){detail=e.toString();}
    StringBuilder observed=new StringBuilder();for(long[] s:stores)observed.append(String.format("%x=%x/%d ",s[0],s[1],s[2]));
    total++;if(ok)passed++;p.println(Integer.toHexString(ip)+",\""+ins+"\","+ok+",\""+observed+"\",\""+detail.replace('"','\'')+"\"");
   }
  }
  try(PrintWriter p=new PrintWriter(new File(out,"summary.txt"),StandardCharsets.UTF_8)){p.println("Passed="+passed+" total="+total);p.println("Selected memory/stack effects only. Not FLAGS, interrupts, complete call/return emulation or an architecture-equivalence proof.");}
 }
}
