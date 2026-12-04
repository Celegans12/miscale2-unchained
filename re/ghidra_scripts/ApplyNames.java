// Arg: path to a "hexaddr name" file. Renames functions (creates Thumb ones if missing).
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.math.BigInteger;
public class ApplyNames extends GhidraScript {
    public void run() throws Exception {
        int n = 0;
        for (String line : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            line = line.trim(); if (line.isEmpty() || line.startsWith("#")) continue;
            String[] p = line.split("\s+");
            Address a = toAddr(Long.decode(p[0]));
            if (currentProgram.getMemory().getBlock(a) == null) continue;
            Function f = getFunctionAt(a);
            if (f == null) {
                clearListing(a, a.add(1));
                currentProgram.getProgramContext().setValue(currentProgram.getRegister("TMode"), a, a.add(1), BigInteger.ONE);
                disassemble(a); f = createFunction(a, null);
            }
            if (f != null) { f.setName(p[1], SourceType.USER_DEFINED); n++; }
        }
        println("renamed " + n);
    }
}
