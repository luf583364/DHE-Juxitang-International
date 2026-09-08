/* Local WebGL2 material renderer. Rounded, individually oriented resin grains;
   one fixed studio light, depth-tested contacts and a soft shadow map. */
(() => {
  'use strict';
  window.createPelletRenderer = (canvas) => {
    const gl = canvas.getContext('webgl2', { alpha: true, antialias: false, preserveDrawingBuffer: true });
    if (!gl) return null;
    function program(vertex, fragment) {
      const shaders = [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]].map(([type, source]) => {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, '#version 300 es\n' + source); gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
        return shader;
      });
      const result = gl.createProgram();
      shaders.forEach((s) => gl.attachShader(result, s)); gl.linkProgram(result);
      shaders.forEach((s) => gl.deleteShader(s));
      if (!gl.getProgramParameter(result, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(result));
      return result;
    }
    const projection = `
      vec3 lightSpace(vec3 p) {
        return vec3(dot(p,vec3(.894427,0.,.447214))/420.,
          dot(p,vec3(.357771,.6,-.715542))/420.,
          -dot(p,vec3(-.268328,.8,.536656))/700.);
      }
    `;
    const vertex = `
      precision highp float;
      layout(location=0) in vec3 position;
      layout(location=1) in vec3 normal;
      layout(location=2) in vec4 placement;
      layout(location=3) in vec4 rotation;
      layout(location=4) in vec4 appearance;
      uniform vec4 viewport;
      uniform bool shadowPass;
      out vec3 worldNormal;
      out vec3 worldPosition;
      out vec3 lightCoord;
      out float tint;
      out vec3 grainPosition;
      out float variation;
      ${projection}
      void main() {
        vec3 c=cos(rotation.xyz), s=sin(rotation.xyz);
        mat3 rx=mat3(1,0,0, 0,c.x,s.x, 0,-s.x,c.x);
        mat3 ry=mat3(c.y,0,-s.y, 0,1,0, s.y,0,c.y);
        mat3 rz=mat3(c.z,s.z,0, -s.z,c.z,0, 0,0,1);
        mat3 rot=rz*ry*rx;
        vec3 dimension=vec3(appearance.x,appearance.y,appearance.z);
        // Small extrusion irregularities vary by grain, never a perfect bead.
        float irregular=1.+.035*sin(atan(position.z,position.x)*3.+rotation.w)*position.y;
        vec3 local=position*dimension*placement.w;
        local.xz*=irregular;
        vec3 p=placement.xyz+rot*local;
        worldPosition=p;
        worldNormal=normalize(rot*(normal/dimension));
        lightCoord=lightSpace(p)*.5+.5;
        tint=appearance.w;
        grainPosition=position;
        variation=rotation.w;
        if(shadowPass) gl_Position=vec4(lightSpace(p),1.);
        else {
          vec2 pixel=vec2(viewport.x*.5+p.x*viewport.z,viewport.w+(p.z*.65-p.y*.9)*viewport.z);
          gl_Position=vec4(pixel.x/viewport.x*2.-1.,1.-pixel.y/viewport.y*2.,-(p.z*.9+p.y*.65)/800.,1.);
        }
      }
    `;
    const shadowCode = `
      uniform sampler2D shadowMap;
      float visibility(vec3 coord, float bias) {
        float lit=0.;
        for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) {
          float d=texture(shadowMap,coord.xy+vec2(x,y)/2048.).r;
          lit+=step(coord.z-bias,d);
        }
        return lit/9.;
      }
    `;
    const material = program(vertex, `
      precision highp float;
      in vec3 worldNormal; in vec3 worldPosition; in vec3 lightCoord; in float tint;
      in vec3 grainPosition; in float variation;
      out vec4 color;
      ${shadowCode}
      void main() {
        vec3 n=normalize(worldNormal);
        vec3 light=normalize(vec3(-.268328,.8,.536656));
        vec3 view=normalize(vec3(0.,.65,.9));
        float nl=max(dot(n,light),0.);
        float lit=visibility(lightCoord,max(.0008,.002*(1.-nl)));
        float nv=max(dot(n,view),0.);
        // Wrapped light and thickness-dependent scattering approximate cloudy resin,
        // rather than chalk's opaque Lambert surface or clear glass refraction.
        float wrap=max((dot(n,light)+.48)/1.48,0.);
        float thickness=sqrt(max(.02,nv));
        float hemi=.17+.07*(n.y*.5+.5);
        float diffuse=wrap*.45*(.42+.58*lit);
        float halfLight=max(dot(n,normalize(light+view)),0.);
        float fresnel=.045+.955*pow(1.-nv,5.);
        float grain=sin(grainPosition.y*53.+variation)*sin(grainPosition.x*47.+grainPosition.z*31.)*.009;
        float spec=(pow(halfLight,26.)*.13+pow(halfLight,105.)*.34)*(.5+.5*lit);
        // A broad upper-right softbox adds the small satin highlight in the reference.
        vec3 fill=normalize(vec3(.55,.9,-.25));
        float softbox=pow(max(dot(n,normalize(fill+view)),0.),48.)*.19;
        float thinGlow=pow(1.-nv,1.8)*(.11+.13*wrap)*(.55+.45*lit);
        float cloud=.92+.08*sin(grainPosition.x*4.+variation)*sin(grainPosition.y*3.);
        vec3 resin=mix(vec3(.86,.90,.89),vec3(.99,.97,.90),.4+.18*sin(variation))*tint;
        vec3 scatter=resin*(hemi+diffuse+grain)*cloud;
        scatter+=vec3(.18,.177,.16)*(1.-nl)*(.6+.4*lit)*thickness;
        vec3 value=scatter+vec3(spec+softbox+thinGlow+fresnel*.07);
        float opacity=clamp(.85+thickness*.10+fresnel*.05,.87,.98);
        color=vec4(pow(value,vec3(1./2.2)),opacity);
      }
    `);
    const depth = program(vertex, 'precision highp float; out vec4 color; void main(){color=vec4(1.);}');
    const ground = program(`
      precision highp float;
      uniform vec4 viewport;
      out vec3 lightCoord; out vec2 groundPosition;
      ${projection}
      void main(){
        vec2 q=vec2((gl_VertexID==1||gl_VertexID==2)?1.:-1.,gl_VertexID>=2?1.:-1.);
        vec3 p=vec3(q.x*450.,0.,q.y*500.);
        vec2 pixel=vec2(viewport.x*.5+p.x*viewport.z,viewport.w+p.z*.65*viewport.z);
        gl_Position=vec4(pixel.x/viewport.x*2.-1.,1.-pixel.y/viewport.y*2.,-p.z*.9/800.,1.);
        lightCoord=lightSpace(p)*.5+.5; groundPosition=p.xz;
      }
    `, `
      precision highp float;
      in vec3 lightCoord; in vec2 groundPosition; out vec4 color;
      ${shadowCode}
      void main(){
        float contact=1.-visibility(lightCoord,.0015);
        float ambient=exp(-dot(groundPosition/vec2(185.,160.),groundPosition/vec2(185.,160.))*2.5)*.17;
        color=vec4(.012,.017,.013,contact*.34+ambient);
      }
    `);

    // Revolved, softly bevelled short extrusion; cap rings retain cut faces.
    const profile = [[-1,.02],[-1,.7],[-.99,.88],[-.94,.97],[-.8,1],[-.4,1.025],[.1,1.02],[.62,1],[.84,.98],[.96,.91],[1,.72],[1,.02]];
    const vertices=[], indices=[], segments=24;
    profile.forEach(([y,r],row)=>{
      const prev=profile[Math.max(0,row-1)], next=profile[Math.min(profile.length-1,row+1)];
      const dy=next[0]-prev[0], dr=next[1]-prev[1], length=Math.hypot(dy,dr)||1;
      for(let j=0;j<=segments;j++){
        const a=j/segments*Math.PI*2, c=Math.cos(a), s=Math.sin(a);
        vertices.push(r*c,y,r*s,dy/length*c,-dr/length,dy/length*s);
        if(row<profile.length-1 && j<segments){
          const at=row*(segments+1)+j, below=at+segments+1;
          indices.push(at,below,at+1,at+1,below,below+1);
        }
      }
    });
    const vao=gl.createVertexArray(); gl.bindVertexArray(vao);
    const mesh=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,mesh); gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);
    for(let i=0;i<2;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,24,i*12);}
    const element=gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,element); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices),gl.STATIC_DRAW);
    const instances=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,instances);
    for(let i=2;i<=4;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,4,gl.FLOAT,false,48,(i-2)*16);gl.vertexAttribDivisor(i,1);}
    gl.bindVertexArray(null);
    const depthTexture=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,depthTexture);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.DEPTH_COMPONENT24,2048,2048,0,gl.DEPTH_COMPONENT,gl.UNSIGNED_INT,null);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    const framebuffer=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER,framebuffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,depthTexture,0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) throw new Error('Unsupported shadow framebuffer');
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    let instanceData=new Float32Array(0), view=[1,1,1,0];
    function use(prog, shadow=false){
      gl.useProgram(prog);
      gl.uniform4fv(gl.getUniformLocation(prog,'viewport'),view);
      gl.uniform1i(gl.getUniformLocation(prog,'shadowPass'),shadow?1:0);
      gl.uniform1i(gl.getUniformLocation(prog,'shadowMap'),0);
    }
    return {
      resize(width,height,scale,baseY){
        // Supersample instead of per-primitive MSAA: stable blended grain edges.
        const dpr=Math.min(Math.max(devicePixelRatio||1,1.5),2);
        canvas.width=Math.round(width*dpr); canvas.height=Math.round(height*dpr);
        view=[width,height,scale,baseY];
      },
      draw(grains){
        if(gl.isContextLost()) return;
        gl.disable(gl.DITHER);
        if(instanceData.length!==grains.length*12) instanceData=new Float32Array(grains.length*12);
        // Far-to-near instance order gives lightly transmitting resin sensible
        // overlap; the shadow pass remains opaque as a deliberate approximation.
        const ordered=[...grains].sort((a,b)=>(a.z*.9+a.y*.65)-(b.z*.9+b.y*.65));
        ordered.forEach((g,i)=>{
          const sx=Math.sin(g.tilt),cx=Math.cos(g.tilt),sy=Math.sin(g.angle),cy=Math.cos(g.angle),sz=Math.sin(g.roll),cz=Math.cos(g.roll);
          const axisX=sz*cy,axisY=sz*sy*sx+cz*cx,axisZ=-sz*sy*cx+cz*sx;
          const radial=Math.hypot(g.sx*axisX,g.sz*axisZ);
          const support=Math.max(...profile.map(([y,r])=>Math.abs(y*g.sy*axisY)+r*radial))*g.r;
          const floorY=Math.max(g.y-.8,support);
          instanceData.set([g.x,floorY,g.z,g.r,g.tilt,g.angle,g.roll,g.seed,g.sx,g.sy,g.sz,g.shade],i*12);
        });
        gl.bindBuffer(gl.ARRAY_BUFFER,instances); gl.bufferData(gl.ARRAY_BUFFER,instanceData,gl.DYNAMIC_DRAW);
        gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.depthMask(true);
        gl.bindFramebuffer(gl.FRAMEBUFFER,framebuffer); gl.viewport(0,0,2048,2048); gl.clear(gl.DEPTH_BUFFER_BIT);
        // Do not bind the attached texture while drawing its depth pass.
        gl.bindTexture(gl.TEXTURE_2D,null);
        use(depth,true); gl.bindVertexArray(vao); gl.drawElementsInstanced(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0,grains.length);
        gl.bindFramebuffer(gl.FRAMEBUFFER,null); gl.viewport(0,0,canvas.width,canvas.height);
        gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
        gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,depthTexture);
        gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
        use(ground);gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLE_FAN,0,4);
        gl.enable(gl.BLEND);gl.depthMask(false);gl.enable(gl.CULL_FACE);gl.cullFace(gl.BACK);
        use(material);gl.bindVertexArray(vao);
        gl.drawElementsInstanced(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0,grains.length);
        gl.depthMask(true);gl.disable(gl.CULL_FACE);gl.disable(gl.BLEND);
        gl.bindVertexArray(null);
      }
    };
  };
})();
