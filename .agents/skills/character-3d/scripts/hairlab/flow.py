"""Curved layers cut from a shared head envelope for the parted bob."""
from math import sin, cos, radians
import numpy as np
from .geometry import arc, ease, resample
from .dressing import fair
from .layered import spline, loop


def curtain(cfg, tier, outer, top, side, radii, root, summit, az, start, step,
            sign, height, radius, turn, rng):
    """Place neighbouring strips at regular intervals on one elliptical shell.

    The outer drape turns along the shell, never radially back through the
    blue lining. Only the underlayer rolls into the free space at the neck.
    """
    rx,ry,rz=radii
    d,v=cfg["dress"],cfg["layered"]
    a,b,f,g,l,e=rng
    angle=min(az,360-az)
    theta=radians(angle)
    rear=ease((angle-98)/64)
    temple=1-ease((angle-start)/46)
    r1=side-((1-tier)*d["tier_spacing_mm"])
    r2=ry*1.28+8-(1-tier)*d["tier_spacing_mm"]
    variation=d["tip_spread_mm"]
    axis=np.array([cos(theta),sign*sin(theta),0])
    def surface(u,z,depth=0.,sweep=0.):
        phi=theta+sweep
        return np.array([sign*(r1*u+depth)*sin(phi),-(r2*u+depth)*cos(phi),z])
    def turn_by(mm):
        return mm/(r1*.55+r2*.45)
    sway=turn_by(d["side_flow_mm"])*(.06+.89*temple+.19*(1-rear))
    back=radians(d["rear_turn_deg"])*rear*(.93-.33*ease((angle-142)/37))
    drift=turn_by(v["tier_sweep_mm"])*(.38+.61*temple)
    top_z=top-9*(1-tier)
    shoulder=surface(.865,top_z*.445,sweep=.26*sway)
    upper=surface(.595,top_z*(.778-.085*temple),sweep=.10*sway)
    upper[1]+=root[1]*.43
    shoulder[1]+=root[1]*.12
    lane=g*variation*.45+v["tail_splay_mm"]*.63
    if outer:
        # Lower ends keep their azimuth order. Ease out along a diagonal
        # without the old circular hook that plunged into the underlayer.
        z=height+4-10*temple+variation*.55*l-6*rear
        end=back-drift*(1-rear)*(1-.65*temple)+turn_by(f*variation*.55)
        middle=surface(1.,rz*.08,lane*.37,.79*sway+end*.035)
        bend=surface(1.,.47*z,lane+.5*v["bow_mm"],.70*sway+end*.18)
        lower=surface(1.,.85*z,lane+3.,.28*sway+end*.55)
        tip=surface(1.,z,lane-6+3*a,end)
        tuck=d["temple_turn_mm"]*temple**2
        if tuck>.25:
            # Guide the open edge around the cheek. When seen at 42 degrees
            # a simple forward sweep ends in a long spike beside the jaw.
            lower[2]+=.12*min(tuck,abs(z))
            elbow=tip+np.array([sign*1.5,-.14*tuck,.19*tuck])
            tip+=np.array([-sign*tuck,-.19*tuck,.06*tuck])
            p=spline([root,summit,upper,shoulder,middle,bend,lower,elbow,tip])
        else:
            p=spline([root,summit,upper,shoulder,middle,bend,lower,tip])
    else:
        # Ease from the common comb direction to the terminal hook. Vary the
        # radius instead of applying unrelated displacements to successive rows.
        radius*=.92+.06*rear
        height-=5*temple
        z=height+radius*sin(radians(min(abs(turn),90)))
        lay=.09*back-.22*drift*(1-rear)+turn_by(23*temple)
        bias=variation*.76*f
        base=surface(1.,rz*.04,lane*.44,.86*sway)
        belly=surface(1.,.57*z,1.21*lane+bias*.47+v["bow_mm"]*.48,.54*sway+lay*.30)
        lip=surface(1.,z,1.24*lane+bias,lay)
        lead=surface(1.,.84*z,1.28*lane+bias,lay*.73+.21*sway)
        p=spline([root,summit,upper,shoulder,base,belly,lead,lip])
        radial=np.array([sign*sin(theta+lay),-cos(theta+lay),0])
        inward=-radial*(.62+.25*rear)+sign*axis*(-.94+1.78*rear+.21*e+.19*temple)
        p=loop(p,radius,turn,inward)
    width=.5*(r1+r2)*radians(step)*(d["overlap"]+.13*(1-tier)+.09*a)
    if d["flow"] and not outer:
        cfgflow=d["flow"]
        t=arc(p)
        # Recess the lining under the whole dark cap. Close neighbours share
        # a roll. Only the exposed ends of each roll fan out.
        along=ease((t-.24)/.39)
        p[:,1]-=cfgflow["liner_inset_mm"]*along*rear
        p[:,1]-=cfgflow["nape_tuck_mm"]*.71*ease((20-p[:,2])/104.)*rear
        phase=np.pi*(angle-start)/(3.*step)
        relief=cfgflow["curl_relief_mm"]
        wave=np.sin(phase+.45*sign)
        bend=ease((t-.58)/.40)
        if "atlas" in cfgflow:
            if any(band.get("zone")=="pair" for band in cfgflow["bands"].values()):
                # The underlayer must sit behind the common part or its
                # fan ends will poke through the start of both outer arcs.
                cap=ease((angle-112)/38)*ease((p[:,2]-58)/62)
                p[:,1]-=17*cap
                p[:,2]-=9*cap
                # Reserve depth for the returning ends above the blue roll.
                tuck=ease((angle-103)/38)*ease((48-p[:,2])/85.)
                p[:,1]-=tuck*(8-5*ease((-p[:,2]-82)/30.))
            # Preserve the fan carried by a whole roll. Let the last arc
            # diverge slightly; do not pull both sides through the nape.
            rim=ease((t-.61)/.29)
            gather=1.-ease((angle-147)/32.)
            p[:,0]+=sign*(relief*(.57+.59*wave)*np.sin(np.pi*bend)
                            -(4.+10*gather)*(1.-temple)*bend)
            p[:,1]+=ease((t-.67)/.23)*rear*(9.+3.5*wave)
            p[:,2]+=relief*(.55*wave+.24*l-.36)*ease((t-.66)/.26)
            p[:,2]+=6.5*rim*ease((t-.88)/.12)
            return p,axis,width*.88
        p[:,0]+=sign*(relief*(.61+.79*wave)*np.sin(np.pi*bend)
                      -22.*(1.-temple)*bend)
        p[:,2]+=relief*(.17+.67*wave+.26*l)*ease((t-.7)/.28)
        width*=.94
    return p,axis,width


def side_arc(cfg,root,sign,side,ry,rz,eye,idx,rng):
    """Front reach and side sweep share the same height landmarks.

    From the ear outward one loop climbs up the back, the other rolls under
    it. The two projections meet at the same shoulder and turning station.
    """
    v=cfg["layered"]
    a,b,d,g,e,f=rng
    high=idx==2
    radius=v["loop_reach_mm"]
    crown=rz*.9
    rear=1.25*ry+radius*.55
    curl=eye+v["loop_lift_mm"]+d*8-(4 if high else 37)
    mid=side+radius*(.24+.10*b)
    out=side+radius*(.65+.18*b)
    if high:
        xs=[.65*side, .82*side, .83*side, .72*side, .55*side, .43*side]
        ys=[.27*ry,.49*ry,.69*rear,.89*rear,1.02*rear,1.095*rear]
        zs=[crown,crown*.76,crown*.48,crown*.24,curl+25,curl]
    else:
        xs=[.68*side, .91*side, mid, out, out+2, out-7]
        ys=[-.32*ry,-.10*ry,.15*rear,.32*rear,.50*rear,.61*rear]
        zs=[crown,crown*.65,crown*.32,-.06*crown,curl+18,curl]
    p=spline(np.vstack((root,np.column_stack((sign*np.array(xs),ys,zs)))))
    toward=np.array([-sign*(.27 if high else 1.),-1.0 if high else -.22,0.])
    q=loop(p,26+3*b,(.96+.09*d)*v["loop_turn_deg"],toward)
    # Bound the distance from the skull also at three-quarter angles.
    # Independent front / side extents otherwise form a box at the corners.
    radial=np.linalg.norm(q[:,:2],axis=1)
    cap=side+radius*1.27
    q[:,:2]*=(1.-np.logaddexp(0,(radial-cap)/4.)*4/np.maximum(radial,.01))[:,None]
    return resample(q,len(q))


def rear_lock(cfg,sign,index,eye,part,side,ry,rz,top,rng):
    """Long diagonal strokes ride a shared convex surface across the back."""
    d,v=cfg["dress"],cfg["layered"]
    f=index/max(1,v["back_pairs"]-1)
    a,b,e,g,_,_=rng
    x=(.25+.51*f)*side
    reach=v["back_cross_mm"]*(1-.74*f)*(.84+.16*sign*(1-2*f))-.27*side*f**3+3*e
    low=eye+25-f*48+3*a+sign*(3+5*f)
    # Draw x/z first. Sample depth from the support at those x/z coordinates.
    route=spline([[part,0,top-23],[sign*x*.26,0,top-31],
                  [sign*x*.82,0,rz*(.89-.12*f)],
                  [sign*x,0,rz*(.62-.30*f)],[sign*x*.81,0,low+51],
                  [sign*x*.4,0,low+24],[sign*(x*.18-reach*.46),0,low+7],
                  [-sign*reach,0,low]])
    xx,_,zz=route.T
    radius=side+v["tail_splay_mm"]*.61+6
    breadth=ry*1.28+10+v["tail_splay_mm"]*.63
    factor=np.sqrt(np.maximum(.045,1-(xx/radius)**2))
    envelope=np.sqrt(np.maximum(.07,1-(np.maximum(zz-9,0)/(top-7))**2))
    route[:,1]=breadth*factor*envelope
    route[:,1]+=(-19+ease((arc(route)-.22)/.36)*(16+d["root_depth_mm"]+1.2*b+f*2))
    # Let the outside pair disappear back into the main curtain.
    route[:,1]-=ease((arc(route)-.69)/.29)*(3+9*f**3)
    return resample(route,len(route))


def finish_path(cfg,kind,path):
    """Fair the planned route over physical distance rather than point count."""
    factor={"tuft":.50,"loop":.82,"thread":.73,"cheek":.83,"lace":1.6,
            "under":1.35,"veil":1.8,"fringe":.83}.get(kind,1.)
    return resample(fair(path,cfg["dress"]["guide_smooth_mm"]*factor),len(path))
