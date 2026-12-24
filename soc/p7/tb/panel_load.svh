// 由两个整机测试平台共用。沿用 store_word，等待每笔 ICB 写成功应答。
// 头部长度以字为单位，不包含头。空白槽尾不传输，原地址步长保持不变。
task automatic load_streamed_task(input integer layer_id);
    integer base, count, loaded;
    begin
        loaded=0;
        store_word(32'ha0000040,32'h4b74b400);
        for(integer s=0;s<4;s=s+1)begin
            base=s*1024;
            if(^xwords[base]===1'bx || xwords[base]==0 || xwords[base]>1000)
                $fatal(1,"X_LENGTH slot=%0d",s);
            count=xwords[base]+9;
            for(integer i=0;i<count;i=i+1)store_word(XBASE+4*(base+i),xwords[base+i]);
            loaded=loaded+count;
        end
        for(integer i=0;i<256;i=i+1)store_word(BBASE+4*i,bias[i]);
        store_word(32'ha0000020,layer_id);store_word(32'ha0000024,XBASE);
        store_word(32'ha0000028,WBASE);store_word(32'ha000002c,BBASE);
        store_word(32'ha0000030,YBASE);
        store_word(32'ha0000000,layer_id+1);
        for(integer g=0;g<16;g=g+1)begin
            for(integer s=0;s<4;s=s+1)begin
                base=(4*g+s)*256;
                if(^wwords[base]===1'bx || wwords[base]==0 || wwords[base]>160)
                    $fatal(1,"W_LENGTH group=%0d slot=%0d",g,s);
                count=wwords[base]+2;
                for(integer i=0;i<count;i=i+1)store_word(WBASE+4*(base+i),wwords[base+i]);
                loaded=loaded+count;
            end
            store_word(32'ha0000040,32'h4b74b400+g+1);
        end
        $display("STREAM_LOAD layer=%0d data_words=%0d progress_writes=17",layer_id,loaded+256);
    end
endtask
