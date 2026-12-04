// SPDX-License-Identifier: GPL-3.0-only
import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.CompilerSpecID;
public class DosCompilerInspect extends GhidraScript {
 public void run() throws Exception {
  try {println(currentProgram.getLanguage().getCompilerSpecByID(new CompilerSpecID("dos-register-state")).toString());}
  catch(Throwable e){e.printStackTrace();throw e;}
 }
}
