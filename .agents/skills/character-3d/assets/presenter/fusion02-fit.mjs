/** Keep the inner facing behind the white binding in bind space.
 * Only older assets without panel tags need vertex ranges and anchors. */
import {MathUtils} from 'three'

export function seatCapeFacing(parts, facing) {
    const geo = parts.Coat.geometry, p = geo.attributes.position
    if (geo.userData.facingSeated) return true
    const mask = geo.attributes._nxfacing
    // Old recordings have no per-vertex panel labels. Guard their original fit.
    if (!mask) {
        // Standalone archived projects can still use the original atlas anchors.
        if (!facing) facing = {count:18720, start:10800, x:[13140,-.06535], y:[15706,1.23482]}
        if (p.count !== facing.count || !facing.x || !facing.y || !Number.isInteger(facing.start) ||
            Math.abs(p.getX(facing.x[0])-facing.x[1]) > .0001 ||
            Math.abs(p.getY(facing.y[0])-facing.y[1]) > .0001 ||
            p.count <= Math.max(facing.x[0],facing.y[0],facing.start)) return false
    } else if (mask.count !== p.count) return false
    const ramp = MathUtils.smoothstep
    for (let i = mask ? 0 : facing.start; i < p.count; i++) {
        if (mask && !mask.getX(i)) continue
        const x = Math.abs(p.getX(i)), y = p.getY(i), z = p.getZ(i)
        const span = ramp(y,1.176,1.203)*(1-ramp(y,1.244,1.260))
        const strip = 1-ramp(Math.abs(x-(.059+.24*(1.24-y))),.009,.021)
        const weight = span*strip*ramp(z,.153,.166)
        if (weight > 0) p.setZ(i,z-(facing?.clearance ?? .0028)*weight)
    }
    p.needsUpdate = true
    geo.userData.facingSeated = true
    return true
}
