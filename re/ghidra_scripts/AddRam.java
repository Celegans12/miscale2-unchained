// Pre-script: add an uninitialized RAM block at 0x400000 (Beken BK343x RAM) so pointers resolve.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.mem.*;
public class AddRam extends GhidraScript {
    public void run() throws Exception {
        Memory m = currentProgram.getMemory();
        if (m.getBlock(toAddr(0x400000)) == null) {
            MemoryBlock b = m.createUninitializedBlock("RAM", toAddr(0x400000), 0x10000, false);
            b.setRead(true); b.setWrite(true); b.setExecute(true);
        }
        // Thumb-mode off by default; set entry at the vector table
        createLabel(toAddr(0x19020), "vectors", true);
        addEntryPoint(toAddr(0x19020));
        disassemble(toAddr(0x19020));
    }
}
