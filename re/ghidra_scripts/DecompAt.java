// Args: outfile addr1 addr2 ... ; creates Thumb functions where missing and decompiles them.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
import java.math.BigInteger;
public class DecompAt extends GhidraScript {
    public void run() throws Exception {
        String[] a = getScriptArgs();
        DecompInterface di = new DecompInterface(); di.openProgram(currentProgram);
        try (PrintWriter pw = new PrintWriter(new FileWriter(a[0]))) {
            for (int i = 1; i < a.length; i++) {
                Address t = toAddr(Long.decode(a[i]));
                Function f = getFunctionAt(t);
                if (f == null) {
                    clearListing(t, t.add(1));
                    currentProgram.getProgramContext().setValue(currentProgram.getRegister("TMode"), t, t.add(1), BigInteger.ONE);
                    disassemble(t); f = createFunction(t, null);
                }
                if (f == null) { pw.println("// no function at " + t); continue; }
                DecompileResults r = di.decompileFunction(f, 120, monitor);
                pw.println("// ==== " + f.getName() + " @ " + t);
                pw.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "// failed " + r.getErrorMessage());
            }
        }
    }
}
